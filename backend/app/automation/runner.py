"""Automation job runner: navigates an allowed mock survey and completes it."""
from __future__ import annotations

import asyncio
import time
from typing import Any
from uuid import UUID

from app.automation.domain_guard import DomainGuard, load_db_domains
from app.automation.events import bus
from app.automation.question_detector import answer_question, detect_questions
from app.automation.session_manager import capture_screenshot, manager
from app.core.config import get_settings
from app.core.errors import ForbiddenDomainError
from app.core.logging import get_logger

log = get_logger(__name__)


def _db_update(client, table: str, row_id: str, data: dict) -> None:  # noqa: ANN001
    try:
        client.table(table).update(data).eq("id", row_id).execute()
    except Exception:
        log.exception("db update failed on %s %s", table, row_id)


def _db_insert(client, table: str, data: dict) -> dict | None:  # noqa: ANN001
    try:
        resp = client.table(table).insert(data).execute()
        return (resp.data or [None])[0]
    except Exception:
        log.exception("db insert failed on %s", table)
        return None


async def _log(client, job_id: str, user_id: str, level: str, event_type: str, message: str, metadata: dict | None = None) -> None:  # noqa: ANN001
    _db_insert(client, "automation_logs", {
        "job_id": job_id, "user_id": user_id, "level": level,
        "event_type": event_type, "message": message, "metadata": metadata or {},
    })
    await bus.publish(job_id, {
        "job_id": job_id, "status": "running", "event_type": event_type,
        "message": message, "level": level,
    })


async def _heuristic_answer(question: dict, profile: dict) -> Any:
    """Rule-based fallback when AI answering is disabled or fails."""
    t = question["type"]
    opts = question.get("options") or []
    if t in ("radio", "dropdown", "likert"):
        return opts[0] if opts else "1"
    if t == "rating":
        return question.get("validation", {}).get("max") or len(opts) or 5
    if t in ("checkbox", "multiple_choice"):
        return [opts[0]] if opts else []
    if t == "matrix":
        rows = question.get("rows") or []
        return {r: (opts[0] if opts else "Agree") for r in rows}
    demo = (profile or {}).get("demographics") or {}
    qtext = (question.get("text") or "").lower()
    if "name" in qtext:
        return profile.get("name", "Test Participant")
    if "age" in qtext:
        return str(demo.get("age", 30))
    if "country" in qtext:
        return str(demo.get("country", "United Kingdom"))
    if "email" in qtext:
        return "test@example.com"
    return "Test answer"


async def run_automation_job(job_id: str, user_id: str, start_url: str,
                             test_profile: dict | None = None,
                             use_ai: bool = True) -> None:
    """Execute a full automation run for one job row. Runs inside the worker."""
    from app.ai import engine as ai_engine
    from app.core.database import get_service_client

    s = get_settings()
    client = get_service_client()
    guard = DomainGuard(extra_domains=load_db_domains(client))
    report: dict[str, Any] = {
        "questions_processed": 0, "successful_interactions": 0,
        "failed_interactions": 0, "validation_errors": [],
        "screenshots": [], "ai_tokens_used": 0, "ai_cost_usd": 0.0,
        "details": [],
    }
    started = time.monotonic()
    session = None

    try:
        host = guard.assert_allowed(start_url)
    except ForbiddenDomainError as exc:
        _db_update(client, "automation_jobs", job_id, {
            "status": "failed", "error_message": str(exc), "finished_at": "now()",
        })
        await bus.publish(job_id, {"job_id": job_id, "status": "failed", "error_message": str(exc)})
        return

    _db_update(client, "automation_jobs", job_id, {"status": "running", "started_at": "now()"})
    session_row = _db_insert(client, "browser_sessions", {
        "user_id": user_id, "status": "starting", "start_url": start_url, "domain": host,
    })

    async def check_control() -> None:
        """Pause while DB status is 'paused'; abort on 'cancelled'/termination."""
        try:
            row = (
                client.table("automation_jobs").select("status")
                .eq("id", job_id).single().execute()
            )
            status = (row.data or {}).get("status")
        except Exception:
            status = None
        while status == "paused":
            await bus.publish(job_id, {"job_id": job_id, "status": "paused"})
            await asyncio.sleep(1.0)
            try:
                row = (
                    client.table("automation_jobs").select("status")
                    .eq("id", job_id).single().execute()
                )
                status = (row.data or {}).get("status")
            except Exception:
                status = "running"
        if status == "cancelled":
            raise RuntimeError("Job cancelled by user")
    if session_row:
        _db_update(client, "automation_jobs", job_id, {"session_id": session_row["id"]})

    try:
        session = await manager.launch(guard)
        if session_row:
            _db_update(client, "browser_sessions", session_row["id"], {"status": "active"})
        await _log(client, job_id, user_id, "info", "navigation", f"Navigating to {start_url}")

        resp = await session.page.goto(start_url, wait_until="domcontentloaded")
        if resp is None or (resp.status and resp.status >= 400):
            raise RuntimeError(f"Navigation failed (status {resp.status if resp else 'none'})")
        # After load, verify we ended on an allowed host (redirect check).
        guard.assert_allowed(session.page.url)

        report["screenshots"].append(await capture_screenshot(session.page, job_id, "landing"))

        page_num = 0
        total_done = 0
        while True:
            page_num += 1
            await check_control()
            if session.terminated:
                raise RuntimeError("Session terminated by user")

            questions = await detect_questions(session.page)
            _db_update(client, "automation_jobs", job_id, {"total_questions": total_done + len(questions)})

            for idx, q in enumerate(questions):
                await check_control()
                if session.terminated:
                    raise RuntimeError("Session terminated by user")

                report["questions_processed"] += 1
                total_done += 1
                await bus.publish(job_id, {
                    "job_id": job_id, "status": "running",
                    "current_question_index": total_done,
                    "current_question": q.text,
                })
                await _log(client, job_id, user_id, "info", "question",
                           f"Processing question {total_done}: {q.text[:80]}")

                answer = None
                if use_ai:
                    try:
                        r = await ai_engine.generate_answer(
                            q.type, q.text, q.options, q.rows, test_profile or {},
                            user_id=user_id, service_client=client,
                        )
                        answer = r.answer
                        # token accounting handled inside engine via usage logs
                    except Exception as exc:
                        await _log(client, job_id, user_id, "warning", "ai_fallback",
                                   f"AI answer failed ({exc}); using heuristic")
                if answer is None:
                    answer = await _heuristic_answer(
                        {"type": q.type, "options": q.options, "rows": q.rows,
                         "text": q.text, "validation": {}},
                        test_profile or {},
                    )

                ok = await answer_question(session.page, q, answer)
                if ok:
                    report["successful_interactions"] += 1
                else:
                    report["failed_interactions"] += 1
                    report["validation_errors"].append(
                        {"question_id": q.question_id, "message": "interaction failed"})
                    await _log(client, job_id, user_id, "error", "interaction",
                               f"Failed to answer: {q.text[:80]}")
                report["details"].append({"question": q.text[:120], "type": q.type, "ok": ok})

            # Multi-page: look for a Next/Continue button; else submit.
            next_btn = session.page.locator(
                'button:has-text("Next"), button:has-text("Continue"), '
                'a:has-text("Next"), [data-action="next-page"]'
            ).first
            submitted = False
            if await next_btn.count() and await next_btn.is_visible():
                await next_btn.click()
                await session.page.wait_for_load_state("domcontentloaded")
                guard.assert_allowed(session.page.url)
                report["screenshots"].append(
                    await capture_screenshot(session.page, job_id, f"page-{page_num}"))
                continue

            submit_btn = session.page.locator(
                'button[type=submit], input[type=submit], '
                'button:has-text("Submit"), [data-action="submit"]'
            ).first
            if await submit_btn.count() and await submit_btn.is_visible():
                await submit_btn.click()
                submitted = True
                try:
                    await session.page.wait_for_load_state("domcontentloaded")
                except Exception:
                    pass
                guard.assert_allowed(session.page.url)
            report["screenshots"].append(await capture_screenshot(session.page, job_id, "final"))
            await _log(client, job_id, user_id, "info", "submit",
                       "Form submitted" if submitted else "No submit button found; run finished")
            break

        report["duration_seconds"] = round(time.monotonic() - started, 2)
        report["status"] = "completed" if report["failed_interactions"] == 0 else "completed_with_errors"
        _db_update(client, "automation_jobs", job_id, {
            "status": "completed", "progress_percent": 100,
            "report": report, "finished_at": "now()",
        })
        if session_row:
            _db_update(client, "browser_sessions", session_row["id"],
                       {"status": "completed", "ended_at": "now()"})
        await bus.publish(job_id, {
            "job_id": job_id, "status": "completed",
            "progress_percent": 100, "report": report,
        })

    except Exception as exc:
        log.exception("automation job %s failed", job_id)
        report["duration_seconds"] = round(time.monotonic() - started, 2)
        report["status"] = "failed"
        if session:
            report["screenshots"].append(
                await capture_screenshot(session.page, job_id, "error"))
        _db_update(client, "automation_jobs", job_id, {
            "status": "failed", "error_message": str(exc)[:500],
            "report": report, "finished_at": "now()",
        })
        if session_row:
            _db_update(client, "browser_sessions", session_row["id"],
                       {"status": "failed", "ended_at": "now()"})
        await bus.publish(job_id, {
            "job_id": job_id, "status": "failed",
            "error_message": str(exc)[:500], "report": report,
        })
    finally:
        if session:
            await manager.close(session)


def run_automation_job_sync(job_id: str, user_id: str, start_url: str,
                            test_profile: dict | None = None, use_ai: bool = True) -> None:
    """Synchronous entry point for the RQ worker."""
    asyncio.run(run_automation_job(job_id, user_id, start_url, test_profile, use_ai))
