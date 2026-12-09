"""AI endpoints: explain, classify, summarize, usability, usage stats."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Query, Request

from app.ai import engine as ai
from app.api.deps import ServiceDep, UserDep
from app.core.rate_limit import limiter
from app.schemas.ai import (
    ClassifyRequest,
    ClassifyResponse,
    ExplainRequest,
    ExplainResponse,
    SummarizeRequest,
    SummarizeResponse,
    UsageLogOut,
    UsageStatsOut,
    UsabilityAnalyzeRequest,
    UsabilityAnalyzeResponse,
)

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/explain", response_model=ExplainResponse)
@limiter.limit("20/minute")
async def explain(request: Request, body: ExplainRequest, user: UserDep, service: ServiceDep) -> ExplainResponse:
    return await ai.explain_question(
        body.question_text, body.context, user_id=user.id, service_client=service)


@router.post("/classify", response_model=ClassifyResponse)
@limiter.limit("20/minute")
async def classify(request: Request, body: ClassifyRequest, user: UserDep, service: ServiceDep) -> ClassifyResponse:
    return await ai.classify_question(
        body.question_text, body.element_html, user_id=user.id, service_client=service)


@router.post("/summarize", response_model=SummarizeResponse)
@limiter.limit("20/minute")
async def summarize(request: Request, body: SummarizeRequest, user: UserDep, service: ServiceDep) -> SummarizeResponse:
    return await ai.summarize(
        body.text, body.max_sentences, user_id=user.id, service_client=service)


@router.post("/usability", response_model=UsabilityAnalyzeResponse)
@limiter.limit("10/minute")
async def usability(request: Request, body: UsabilityAnalyzeRequest, user: UserDep, service: ServiceDep) -> UsabilityAnalyzeResponse:
    return await ai.analyze_usability(
        body.questions, user_id=user.id, service_client=service)


@router.get("/usage", response_model=list[UsageLogOut])
def usage_logs(user: UserDep, service: ServiceDep,
               limit: int = Query(100, ge=1, le=500)) -> list[UsageLogOut]:
    resp = (
        service.table("ai_usage_logs").select("*")
        .eq("user_id", user.id)
        .order("created_at", desc=True).limit(limit).execute()
    )
    return resp.data or []


@router.get("/usage/stats", response_model=UsageStatsOut)
def usage_stats(user: UserDep, service: ServiceDep) -> UsageStatsOut:
    start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    resp = (
        service.table("ai_usage_logs").select("provider,total_tokens,cost_usd")
        .eq("user_id", user.id).gte("created_at", start.isoformat()).execute()
    )
    rows = resp.data or []
    by_provider: dict[str, dict[str, float]] = {}
    for r in rows:
        p = by_provider.setdefault(r["provider"], {"tokens": 0.0, "cost_usd": 0.0, "calls": 0.0})
        p["tokens"] += r["total_tokens"]
        p["cost_usd"] += float(r["cost_usd"])
        p["calls"] += 1
    budget = 25.0
    try:
        s = service.table("user_settings").select("monthly_ai_budget_usd").eq("user_id", user.id).single().execute()
        if s.data and s.data.get("monthly_ai_budget_usd") is not None:
            budget = float(s.data["monthly_ai_budget_usd"])
    except Exception:
        pass
    total_cost = sum(float(r["cost_usd"]) for r in rows)
    return UsageStatsOut(
        total_tokens=sum(r["total_tokens"] for r in rows),
        total_cost_usd=round(total_cost, 6),
        calls=len(rows),
        by_provider=by_provider,
        monthly_budget_usd=budget,
        budget_remaining_usd=max(0.0, round(budget - total_cost, 6)),
    )
