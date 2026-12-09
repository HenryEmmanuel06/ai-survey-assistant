"""Manual study tracker CRUD."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import UserClientDep, UserDep
from app.schemas.studies import StudyCreate, StudyOut, StudyUpdate
from app.services.db_helpers import delete_row, get_row, insert_row, list_rows, update_row

router = APIRouter(prefix="/studies", tags=["studies"])


@router.get("", response_model=list[StudyOut])
def list_studies(
    user: UserDep, client: UserClientDep,
    status: str | None = Query(default=None),
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
) -> list[StudyOut]:
    filters = {"status": status} if status else None
    return list_rows(client, "studies", user.id, limit, offset, filters=filters)


@router.post("", response_model=StudyOut, status_code=201)
def create_study(body: StudyCreate, user: UserDep, client: UserClientDep) -> StudyOut:
    data = body.model_dump()
    data["user_id"] = user.id
    if data.get("completed_at"):
        data["completed_at"] = data["completed_at"].isoformat()
    return insert_row(client, "studies", data)


@router.get("/{study_id}", response_model=StudyOut)
def get_study(study_id: UUID, user: UserDep, client: UserClientDep) -> StudyOut:
    return get_row(client, "studies", str(study_id), user.id)


@router.patch("/{study_id}", response_model=StudyOut)
def update_study(study_id: UUID, body: StudyUpdate, user: UserDep, client: UserClientDep) -> StudyOut:
    data = body.model_dump(exclude_unset=True)
    if data.get("completed_at"):
        data["completed_at"] = data["completed_at"].isoformat()
    return update_row(client, "studies", str(study_id), user.id, data)


@router.delete("/{study_id}", status_code=204, response_model=None)
def delete_study(study_id: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "studies", str(study_id), user.id)
