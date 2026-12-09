"""AI orchestrator: provider selection, retries, budget checks, usage logging."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from pydantic import BaseModel

from app.ai.base import AIProvider, AIResult, T
from app.ai.gemini_provider import GeminiProvider
from app.ai.openai_provider import OpenAIProvider
from app.core.config import get_settings
from app.core.errors import BudgetExceededError
from app.core.logging import get_logger
from app.schemas.ai import (
    ClassifyResponse,
    ExplainResponse,
    GenerateAnswerResponse,
    SummarizeResponse,
    UsabilityAnalyzeResponse,
)

log = get_logger(__name__)

_PROVIDER_CACHE: dict[str, AIProvider] = {}


def get_provider(name: str | None = None) -> AIProvider:
    s = get_settings()
    name = name or s.ai_provider
    if name in _PROVIDER_CACHE:
        return _PROVIDER_CACHE[name]
    if name == "openai":
        if not s.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY not configured")
        provider = OpenAIProvider(s.openai_api_key, s.openai_model)
    elif name == "gemini":
        if not s.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY not configured")
        provider = GeminiProvider(s.gemini_api_key, s.gemini_model)
    else:
        raise RuntimeError(f"Unknown AI provider: {name}")
    _PROVIDER_CACHE[name] = provider
    return provider


async def _monthly_spend(service_client: Any, user_id: str) -> float:
    """Sum this user's AI spend for the current calendar month."""
    from datetime import datetime, timezone

    start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    try:
        resp = (
            service_client.table("ai_usage_logs")
            .select("cost_usd")
            .eq("user_id", user_id)
            .gte("created_at", start.isoformat())
            .execute()
        )
        return float(sum(r["cost_usd"] for r in (resp.data or [])))
    except Exception:
        log.exception("failed to compute monthly AI spend; defaulting to 0")
        return 0.0


async def _budget_limit(service_client: Any, user_id: str) -> float:
    """Per-user budget from settings, falling back to global default."""
    s = get_settings()
    try:
        resp = (
            service_client.table("user_settings")
            .select("monthly_ai_budget_usd")
            .eq("user_id", user_id)
            .single()
            .execute()
        )
        if resp.data and resp.data.get("monthly_ai_budget_usd") is not None:
            return float(resp.data["monthly_ai_budget_usd"])
    except Exception:
        pass
    return s.ai_monthly_budget_usd


def _log_usage(service_client: Any, user_id: str, operation: str, result: AIResult | None, status: str, latency_ms: int | None) -> None:
    if service_client is None:
        return
    try:
        service_client.table("ai_usage_logs").insert({
            "user_id": user_id,
            "provider": result.provider if result else "unknown",
            "model": result.model if result else "unknown",
            "operation": operation,
            "prompt_tokens": result.prompt_tokens if result else 0,
            "completion_tokens": result.completion_tokens if result else 0,
            "total_tokens": result.total_tokens if result else 0,
            "cost_usd": result.cost_usd if result else 0,
            "latency_ms": latency_ms,
            "status": status,
        }).execute()
    except Exception:
        log.exception("failed to persist ai_usage_log")


async def call_structured(
    *,
    system: str,
    prompt: str,
    response_model: type[T],
    operation: str,
    user_id: str | None = None,
    service_client: Any = None,
    provider_name: str | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
) -> AIResult:
    """Call the configured provider with retries, budget check and usage logging."""
    s = get_settings()
    provider = get_provider(provider_name)

    if user_id and service_client is not None:
        spent = await _monthly_spend(service_client, user_id)
        limit = await _budget_limit(service_client, user_id)
        if spent >= limit:
            _log_usage(service_client, user_id, operation, None, "error", None)
            raise BudgetExceededError(
                f"Monthly AI budget of ${limit:.2f} reached (${spent:.2f} spent)"
            )

    last_exc: Exception | None = None
    for attempt in range(1, s.ai_max_retries + 1):
        result: AIResult | None = None
        try:
            result = await provider.structured(
                system=system,
                prompt=prompt,
                response_model=response_model,
                max_tokens=max_tokens or s.ai_max_tokens,
                temperature=temperature if temperature is not None else s.ai_temperature,
                timeout_s=s.ai_timeout_seconds,
            )
            if user_id:
                _log_usage(service_client, user_id, operation, result, "ok", result.latency_ms)
            return result
        except TimeoutError as exc:
            last_exc = exc
            if user_id:
                _log_usage(service_client, user_id, operation, None, "timeout", None)
        except Exception as exc:
            last_exc = exc
            log.warning("ai call attempt %d failed: %s", attempt, exc)
        if attempt < s.ai_max_retries:
            await asyncio.sleep(min(2 ** attempt, 10))

    if user_id:
        _log_usage(service_client, user_id, operation, None, "error", None)
    raise RuntimeError(f"AI call failed after {s.ai_max_retries} attempts: {last_exc}")


# ---------------- High-level capabilities ----------------

_SYSTEM = "You are an AI assistant specialized in survey research, UX analysis and QA of test survey environments."


async def explain_question(text: str, context: str | None, **kw) -> ExplainResponse:
    prompt = f"Explain this survey question to a tester and flag ambiguities.\nQuestion: {text}\nContext: {context or 'n/a'}"
    r = await call_structured(system=_SYSTEM, prompt=prompt, response_model=ExplainResponse, operation="explain", **kw)
    return ExplainResponse.model_validate(r.data)


async def classify_question(text: str, element_html: str | None, **kw) -> ClassifyResponse:
    prompt = f"Classify the survey question type.\nQuestion: {text}\nHTML: {element_html or 'n/a'}"
    r = await call_structured(system=_SYSTEM, prompt=prompt, response_model=ClassifyResponse, operation="classify", **kw)
    return ClassifyResponse.model_validate(r.data)


async def summarize(text: str, max_sentences: int, **kw) -> SummarizeResponse:
    prompt = f"Summarize the following survey instructions in at most {max_sentences} sentences.\n{text}"
    r = await call_structured(system=_SYSTEM, prompt=prompt, response_model=SummarizeResponse, operation="summarize", **kw)
    return SummarizeResponse.model_validate(r.data)


async def generate_answer(question_type: str, question_text: str, options: list[str], rows: list[str], persona: dict, **kw) -> GenerateAnswerResponse:
    prompt = (
        "Generate a realistic synthetic test answer for this mock survey question, consistent with the persona.\n"
        f"Type: {question_type}\nQuestion: {question_text}\nOptions: {json.dumps(options)}\n"
        f"Rows: {json.dumps(rows)}\nPersona: {json.dumps(persona)}\n"
        "For rating/likert return a number or label from options; for matrix return an object {row: answer}; "
        "for checkbox/multiple_choice return a list; for text/textarea return a short string."
    )
    r = await call_structured(system=_SYSTEM, prompt=prompt, response_model=GenerateAnswerResponse, operation="generate_answer", **kw)
    return GenerateAnswerResponse.model_validate(r.data)


async def analyze_usability(questions: list[dict], **kw) -> UsabilityAnalyzeResponse:
    prompt = (
        "Analyze these mock survey questions for usability issues and ambiguity. "
        f"Return issues and an overall_score 0-10.\nQuestions: {json.dumps(questions)}"
    )
    r = await call_structured(system=_SYSTEM, prompt=prompt, response_model=UsabilityAnalyzeResponse, operation="usability", **kw)
    return UsabilityAnalyzeResponse.model_validate(r.data)
