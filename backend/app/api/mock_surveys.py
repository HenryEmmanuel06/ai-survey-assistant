"""Mock survey environment: CRUD, template generation, public take/submit."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request

from app.api.deps import ServiceDep, UserClientDep, UserDep
from app.core.rate_limit import limiter
from app.schemas.surveys import (
    MockSurveyCreate,
    MockSurveyDetail,
    MockSurveyOut,
    MockSurveyUpdate,
    QuestionCreate,
    QuestionOut,
    ResponseOut,
    ResponseSubmit,
)
from app.services.db_helpers import delete_row, get_row, insert_row, list_rows, update_row
from app.services.mock_survey_service import (
    template_survey,
    validate_answers,
)

router = APIRouter(prefix="/mock-surveys", tags=["mock-surveys"])
public_router = APIRouter(prefix="/public/mock-surveys", tags=["mock-surveys-public"])


# ---------------- Authenticated CRUD ----------------

@router.get("", response_model=list[MockSurveyOut])
def list_surveys(
    user: UserDep, client: UserClientDep,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
) -> list[MockSurveyOut]:
    return list_rows(client, "mock_surveys", user.id, limit, offset)


@router.post("", response_model=MockSurveyDetail, status_code=201)
def create_survey(body: MockSurveyCreate, user: UserDep, client: UserClientDep) -> MockSurveyDetail:
    survey = insert_row(client, "mock_surveys", {
        "user_id": user.id,
        "title": body.title,
        "description": body.description,
        "config": body.config,
    })
    questions = _insert_questions(client, survey["id"], user.id, body.questions)
    return {**survey, "questions": questions}


@router.post("/template", response_model=MockSurveyDetail, status_code=201)
def create_from_template(user: UserDep, client: UserClientDep) -> MockSurveyDetail:
    """Insert the built-in template covering every supported question type."""
    tpl = template_survey(user.id)
    questions = tpl.pop("questions")
    survey = insert_row(client, "mock_surveys", tpl)

    # Insert raw dicts: template conditionals use a marker form (no UUID yet).
    inserted: list[dict] = []
    for q in questions:
        marker_cond = q.pop("conditional", None)
        row = _insert_question(client, survey["id"], user.id, QuestionCreate.model_validate(q))
        if marker_cond:
            row["__pending_cond"] = marker_cond
        inserted.append(row)

    # Resolve marker conditionals: 'depends_on' defaults to previous question.
    for i, row in enumerate(inserted):
        pending = row.pop("__pending_cond", None)
        if pending and i > 0:
            dep_id = pending.get("depends_on_question_id") or inserted[i - 1]["id"]
            new_cond = {"depends_on_question_id": dep_id, "expected_value": pending.get("expected_value")}
            client.table("mock_survey_questions").update({"conditional": new_cond}).eq("id", row["id"]).execute()
            row["conditional"] = new_cond
    return {**survey, "questions": inserted}


@router.get("/{survey_id}", response_model=MockSurveyDetail)
def get_survey(survey_id: UUID, user: UserDep, client: UserClientDep) -> MockSurveyDetail:
    survey = get_row(client, "mock_surveys", str(survey_id), user.id)
    questions = _list_questions(client, str(survey_id), user.id)
    return {**survey, "questions": questions}


@router.patch("/{survey_id}", response_model=MockSurveyOut)
def update_survey(survey_id: UUID, body: MockSurveyUpdate, user: UserDep, client: UserClientDep) -> MockSurveyOut:
    return update_row(client, "mock_surveys", str(survey_id), user.id, body.model_dump(exclude_unset=True))


@router.delete("/{survey_id}", status_code=204, response_model=None)
def delete_survey(survey_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "mock_surveys", str(survey_id), user.id)


@router.post("/{survey_id}/questions", response_model=QuestionOut, status_code=201)
def add_question(survey_id: UUID, body: QuestionCreate, user: UserDep, client: UserClientDep) -> QuestionOut:
    get_row(client, "mock_surveys", str(survey_id), user.id)
    return _insert_question(client, str(survey_id), user.id, body)


@router.delete("/{survey_id}/questions/{question_id}", status_code=204, response_model=None)
def remove_question(survey_id: UUID, question_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "mock_survey_questions", str(question_id), user.id)


@router.get("/{survey_id}/responses", response_model=list[ResponseOut])
def list_responses(survey_id: UUID, user: UserDep, client: UserClientDep) -> list[ResponseOut]:
    get_row(client, "mock_surveys", str(survey_id), user.id)
    resp = (
        client.table("mock_survey_responses").select("*")
        .eq("survey_id", str(survey_id)).eq("user_id", user.id)
        .order("created_at", desc=True).execute()
    )
    return resp.data or []


# ---------------- Public endpoints (automation/browser target) ----------------
# These are intentionally token-free: they only expose mock test surveys and
# never real user data. They must only be reachable for localhost deployments.

@public_router.get("/{survey_id}")
def public_survey(survey_id: UUID, service: ServiceDep) -> dict:
    """Survey + visible questions for the public take-page renderer."""
    resp = service.table("mock_surveys").select("*").eq("id", str(survey_id)).maybe_single().execute()
    if resp.data is None:
        raise HTTPException(404, "survey not found")
    questions = (
        service.table("mock_survey_questions").select("*")
        .eq("survey_id", str(survey_id)).order("order_index").execute().data or []
    )
    return {"survey": resp.data, "questions": questions}


@public_router.post("/{survey_id}/submit")
@limiter.limit("30/minute")
def public_submit(request: Request, survey_id: UUID, body: ResponseSubmit, service: ServiceDep) -> dict:
    """Validate + store a public submission (used by the take page)."""
    survey = service.table("mock_surveys").select("user_id").eq("id", str(survey_id)).maybe_single().execute()
    if survey.data is None:
        raise HTTPException(404, "survey not found")
    questions = (
        service.table("mock_survey_questions").select("*")
        .eq("survey_id", str(survey_id)).order("order_index").execute().data or []
    )
    # Strip helper keys from answers (only question ids are valid keys).
    valid_ids = {str(q["id"]) for q in questions}
    answers = {k: v for k, v in body.answers.items() if k in valid_ids}

    errors = validate_answers(questions, answers)
    row = service.table("mock_survey_responses").insert({
        "survey_id": str(survey_id),
        "user_id": survey.data["user_id"],
        "job_id": str(body.job_id) if body.job_id else None,
        "test_profile_id": str(body.test_profile_id) if body.test_profile_id else None,
        "answers": answers,
        "validation_errors": errors,
        "status": "validated_failed" if errors else "completed",
        "completed_at": None if errors else datetime.now(timezone.utc).isoformat(),
    }).execute().data[0]
    return {"response_id": row["id"], "ok": not errors, "errors": errors, "status": row["status"]}


# ---------------- helpers ----------------

def _list_questions(client, survey_id: str, user_id: str) -> list[dict]:  # noqa: ANN001
    return (
        client.table("mock_survey_questions").select("*")
        .eq("survey_id", survey_id).eq("user_id", user_id)
        .order("order_index").execute().data or []
    )


def _insert_question(client, survey_id: str, user_id: str, q: QuestionCreate) -> dict:  # noqa: ANN001
    data = q.model_dump()
    data["survey_id"] = survey_id
    data["user_id"] = user_id
    if data.get("conditional") and data["conditional"].get("depends_on_question_id"):
        data["conditional"]["depends_on_question_id"] = str(data["conditional"]["depends_on_question_id"])
    return insert_row(client, "mock_survey_questions", data)


def _insert_questions(client, survey_id: str, user_id: str,  # noqa: ANN001
                      questions: list[QuestionCreate]) -> list[dict]:
    return [_insert_question(client, survey_id, user_id, q) for q in questions]
