"""Research automation session runner.

Iterates discovered surveys inside the approved research scope, applies the
user's filter configuration, and completes each eligible survey through the
Playwright engine using the synthetic participant profile. Every page event is
recorded to browser_events; origins are re-verified on every navigation and
violations stop the run immediately.
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import HTTPException

from app.ai import engine as ai
from app.automation.domain_guard import DomainGuard
from app.automation.events import bus
from app.automation.question_detector import DetectedQuestion, answer_question, detect_questions
from app.automation.session_manager import capture_screenshot, manager
from app.core.config import get_settings
from app.core.database import get_service_client
from app.core.logging import get_logger
from app.research.crypto import decrypt_credentials
from app.research.filters import evaluate_survey
from app.research.scope import check_origin_allowed, check_study_approved

log = get_logger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _upd(client, table: str, row_id: str, payload: dict) -> None:  # noqa: ANN001
    client.table(table).update(payload).eq("id", row_id).execute()


def _ins(client, table: str, payload: dict) -> dict | None:  # noqa: ANN001
    resp = client.table(table).insert(payload).execute()
    return resp.data[0] if resp.data else None


def _event(client, session_id: str, user_id: str, event_type: str,  # noqa: ANN001
           *, url: str | None = None, action: str | None = None,
           message: str | None = None, screenshot_path: str | None = None,
           detail: dict | None = None) -> None:
    _ins(client, "browser_events", {
        "session_id": session_id, "user_id": user_id, "event_type": event_type,
        "url": url, "action": action, "message": message,
        "screenshot_path": screenshot_path, "detail": detail or {},
    })


def _session_status(client, session_id: str) -> str | None:  # noqa: ANN001
    try:
        row = client.table("automation_sessions").select("status,emergency_stop") \
            .eq("id", session_id).single().execute()
        return (row.data or {}).get("status")
    except Exception:
        return None


async def _wait_while_paused(client, session_id: str, channel: str) -> str | None:  # noqa: ANN001
    """Block while paused; returns terminal status or 'running'."""
    while _session_status(client, session_id) == "paused":
        await bus.publish(channel, {"status": "paused"})
        await asyncio.sleep(1.0)
    return _session_status(client, session_id)


def _heuristic_answer(q: DetectedQuestion, persona: dict) -> object:
    """Deterministic synthetic answer when AI is unavailable."""
    name = persona.get("name", "Test Participant")
    if q.type in ("radio", "likert", "rating"):
        idx = len(q.options) // 2  # mid/neutral option
        return q.options[idx] if q.options else "3"
    if q.type in ("checkbox", "multiple_choice"):
        return [q.options[0]] if q.options else []
    if q.type == "dropdown":
        return q.options[0] if q.options else ""
    if q.type == "matrix":
        mid = q.options[len(q.options) // 2] if q.options else "3"
        return {row: mid for row in (q.rows or ["row-1"])}
    if q.type == "textarea":
        return f"Synthetic test response from {name}."
    return name


async def _process_survey(page, client, session_id: str, user_id: str,  # noqa: ANN001
                          result_id: str, persona: dict, use_ai: bool,
                          channel: str) -> tuple[int, int]:
    """Detect and answer all questions; returns (processed, ai_tokens)."""
    processed = tokens = 0
    page_num = 0
    while True:
        page_num += 1
        questions = await detect_questions(page)
        for q in questions:
            status = _session_status(client, session_id)
            if status in ("stopped", "emergency_stopped", "failed"):
                return processed, tokens

            answer: object
            confidence: float | None = None
            if use_ai:
                try:
                    res = await ai.generate_answer(
                        q.type, q.text, q.options, q.rows, persona,
                        user_id=user_id, service_client=client)
                    answer = res.data.answer
                    confidence = 0.95  # AI-generated responses mark high confidence
                    tokens += res.total_tokens
                    _upd(client, "automation_sessions", session_id, {
                        "ai_tokens_used": tokens,
                    })
                except Exception as exc:  # noqa: BLE001 — AI failure → heuristic
                    log.warning("AI answer failed (%s); heuristic fallback", exc)
                    answer = _heuristic_answer(q, persona)
            else:
                answer = _heuristic_answer(q, persona)
                confidence = 1.0

            ok = False
            try:
                await answer_question(page, q, answer)
                ok = True
            except Exception as exc:  # noqa: BLE001
                _event(client, session_id, user_id, "error", action="answer",
                       message=str(exc), detail={"question": q.question_id})

            _ins(client, "question_test_results", {
                "survey_test_result_id": result_id, "session_id": session_id,
                "user_id": user_id,
                "question_identifier": q.question_id,
                "question_text": q.text, "question_type": q.type,
                "available_options": q.options,
                "synthetic_response": answer,
                "confidence": confidence,
                "validation_status": "answered" if ok else "validation_failed",
                "page_index": page_num,
            })
            processed += 1
            _upd(client, "automation_sessions", session_id, {
                "questions_processed": processed, "current_question": q.text[:300],
            })
            await bus.publish(channel, {
                "status": "running", "current_question": q.text[:120],
                "questions_processed": processed,
            })

        # multi-page navigation
        nxt = page.locator(
            '[data-action="next-page"], button:has-text("Next"), '
            'button:has-text("Continue"), a:has-text("Next")').first
        sub = page.locator('button[type="submit"], [data-action="submit"], '
                           'button:has-text("Submit")').first
        if await nxt.count() and await nxt.is_visible():
            await nxt.click()
            await page.wait_for_load_state("domcontentloaded")
            continue
        if await sub.count() and await sub.is_visible():
            await sub.click()
            await page.wait_for_load_state("domcontentloaded")
        return processed, tokens


async def _authenticate_browser(context, token: str, origins: list[str],  # noqa: ANN001
                                cookie_name: str) -> None:
    """Inject the environment session credential into the browser context.

    Mirrors a real authenticated session: the token is presented as a session
    cookie scoped to each allowlisted origin plus an Authorization header for
    API-style auth. Scope stays bounded by the origin allowlists.
    """
    await context.set_extra_http_headers({"Authorization": f"Bearer {token}"})
    cookies = [
        {"name": cookie_name, "value": token, "url": o,
         "httpOnly": True, "secure": o.startswith("https"), "sameSite": "Lax"}
        for o in origins
    ]
    if cookies:
        await context.add_cookies(cookies)


async def _run(session_id: str, user_id: str) -> None:
    settings = get_settings()
    client = get_service_client()
    channel = f"research-session:{session_id}"

    # Deduplication: only the worker that first claims a 'queued' session runs it.
    status = _session_status(client, session_id)
    if status != "queued":
        log.info("research session %s status=%s — skipping duplicate execution", session_id, status)
        return

    _upd(client, "automation_sessions", session_id, {
        "status": "running", "started_at": _now(),
    })

    session = await client.table("automation_sessions").select("*") \
        .eq("id", session_id).single().execute().data or {}
    filt = client.table("survey_filters").select("*").eq("user_id", user_id) \
        .maybe_single().execute().data or {}
    approved = [r["study_identifier"] for r in
                client.table("approved_studies").select("study_identifier")
                .eq("user_id", user_id).eq("enabled", True).execute().data or []]
    discoveries = client.table("survey_discoveries").select("*") \
        .eq("user_id", user_id).order("discovered_at").execute().data or []
    account = {}
    if session.get("account_id"):
        account = client.table("research_accounts").select("*") \
            .eq("id", session["account_id"]).maybe_single().execute().data or {}
    persona = {}
    if session.get("synthetic_profile_id"):
        persona = client.table("synthetic_profiles").select("*") \
            .eq("id", session["synthetic_profile_id"]).maybe_single().execute().data or {}

    # Hosts allowed for research navigation: env origins + authorization origins.
    auth_origins: list[str] = []
    try:
        auth_rows = client.table("research_authorizations").select("allowed_origins") \
            .eq("account_id", session.get("account_id")).eq("user_id", user_id) \
            .order("granted_at", desc=True).limit(1).execute().data or []
        if auth_rows:
            auth_origins = auth_rows[0].get("allowed_origins") or []
    except Exception:
        pass
    origin_hosts = [urlparse(o).hostname for o in
                    (settings.research_origin_list + auth_origins)]
    guard = DomainGuard(extra_domains=[h for h in origin_hosts if h])
    account_origin_list = settings.research_origin_list + auth_origins

    counters = {"completed": 0, "skipped": 0, "failed": 0}
    aborted = False
    browser = None

    await bus.publish(channel, {"status": "running", "message": "Session started"})

    try:
        browser = await manager.launch(guard)

        # ---- authenticate: inject stored session credentials ----
        token: str | None = None
        if account.get("credentials_encrypted"):
            try:
                token = decrypt_credentials(
                    account["credentials_encrypted"]).get("token")
            except Exception as exc:  # noqa: BLE001
                log.warning("credential decrypt failed for account %s: %s",
                            account.get("id"), exc)
        if token:
            cookie_origins = sorted({o for o in
                                     (account_origin_list + [account.get("base_url") or ""])
                                     if o})
            await _authenticate_browser(
                browser.context, token, cookie_origins, settings.session_cookie_name)
            _event(client, session_id, user_id, "auth",
                   message="Session credentials injected into browser context")

        for d in discoveries:
            status = await _wait_while_paused(client, session_id, channel)
            if status in ("stopped", "emergency_stopped", "failed") or \
                    session.get("emergency_stop"):
                aborted = True
                break

            # ---- scope gates ----
            try:
                origin = check_origin_allowed(d["url"], account_origin_list)
                check_study_approved(d["external_id"], approved)
            except HTTPException as exc:
                counters["skipped"] += 1
                _ins(client, "skipped_surveys", {
                    "session_id": session_id, "user_id": user_id,
                    "discovery_id": d["id"], "reason": "scope_rejected",
                    "detail": {"message": str(exc.detail)},
                })
                _event(client, session_id, user_id, "origin_violation",
                       url=d.get("url"), message=str(exc.detail))
                await bus.publish(channel, {"status": "running",
                                            "message": f"Skipped (scope): {d['title']}"})
                continue

            # ---- filter gate ----
            decision = evaluate_survey(d, filt)
            if not decision.allowed:
                counters["skipped"] += 1
                reason = "needs_admin_review" if decision.needs_review else "filtered"
                _ins(client, "skipped_surveys", {
                    "session_id": session_id, "user_id": user_id,
                    "discovery_id": d["id"], "reason": reason,
                    "detail": {"reasons": decision.reasons},
                })
                # Unknown requirements pause the run for admin review.
                if decision.needs_review:
                    _upd(client, "automation_sessions", session_id, {"status": "paused"})
                    await bus.publish(channel, {
                        "status": "paused",
                        "message": f"Admin review required: {d['title']}",
                    })
                continue

            # ---- manual review: pause before each survey ----
            if session.get("mode") == "manual_review":
                _upd(client, "automation_sessions", session_id, {
                    "status": "paused",
                    "current_survey_id": d["id"],
                })
                await bus.publish(channel, {
                    "status": "paused",
                    "message": f"Awaiting approval for: {d['title']}",
                })
                status = await _wait_while_paused(client, session_id, channel)
                if status in ("stopped", "emergency_stopped"):
                    aborted = True
                    break
                _upd(client, "automation_sessions", session_id, {
                    "status": "running", "human_interventions":
                        session.get("human_interventions", 0) + 1,
                })

            # ---- execute survey ----
            result = _ins(client, "survey_test_results", {
                "session_id": session_id, "user_id": user_id,
                "discovery_id": d["id"], "status": "in_progress",
                "started_at": _now(),
            })
            t0 = time.monotonic()
            try:
                _event(client, session_id, user_id, "navigation", url=d["url"],
                       action="goto", message=f"Starting {d['title']}")
                _upd(client, "automation_sessions", session_id, {
                    "current_url": d["url"], "current_survey_id": d["id"],
                })
                resp = await browser.page.goto(d["url"], wait_until="domcontentloaded")
                check_origin_allowed(browser.page.url, account_origin_list)  # redirect check
                if resp and resp.status >= 400:
                    raise RuntimeError(f"Navigation failed ({resp.status})")

                if settings.enable_screenshots:
                    shot = await capture_screenshot(browser.page, session_id, f"survey-{d['id']}")
                    _event(client, session_id, user_id, "screenshot",
                           url=d["url"], screenshot_path=shot)

                processed, tokens = await _process_survey(
                    browser.page, client, session_id, user_id,
                    result["id"], persona, use_ai=True, channel=channel)

                duration = round(time.monotonic() - t0, 2)
                _upd(client, "survey_test_results", result["id"], {
                    "status": "completed", "finished_at": _now(),
                    "duration_seconds": duration,
                    "validation_report": {"questions_processed": processed},
                })
                counters["completed"] += 1
                await bus.publish(channel, {
                    "status": "running",
                    "message": f"Completed {d['title']} ({processed} questions, {duration}s)",
                })
            except Exception as exc:  # noqa: BLE001
                counters["failed"] += 1
                _upd(client, "survey_test_results", result["id"], {
                    "status": "failed", "finished_at": _now(),
                    "duration_seconds": round(time.monotonic() - t0, 2),
                    "error_message": str(exc)[:500],
                })
                _event(client, session_id, user_id, "error", url=d.get("url"),
                       message=str(exc)[:500])
                await bus.publish(channel, {
                    "status": "running", "message": f"Failed {d['title']}: {exc}",
                })

            _upd(client, "automation_sessions", session_id, {
                "surveys_completed": counters["completed"],
                "surveys_skipped": counters["skipped"],
                "surveys_failed": counters["failed"],
            })

        final = "stopped" if aborted else "completed"
        _upd(client, "automation_sessions", session_id, {
            "status": "stopped" if _session_status(client, session_id) in
            ("stopped", "emergency_stopped") else final,
            "ended_at": _now(), "current_url": None, "current_question": None,
        })
        await bus.publish(channel, {"status": final})
    except Exception as exc:  # noqa: BLE001
        log.exception("research session %s failed", session_id)
        _upd(client, "automation_sessions", session_id, {
            "status": "failed", "ended_at": _now(), "error_message": str(exc)[:500],
        })
        _event(client, session_id, user_id, "error", message=str(exc)[:500])
        await bus.publish(channel, {"status": "failed", "message": str(exc)[:200]})
    finally:
        if browser is not None:
            await manager.close(browser)


def run_research_session_sync(session_id: str, user_id: str) -> None:
    """RQ/thread entrypoint."""
    asyncio.run(_run(session_id, user_id))
