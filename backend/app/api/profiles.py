"""Profiles, user settings, notifications and test profiles."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import UserClientDep, UserDep
from app.schemas.profiles import (
    NotificationOut,
    NotificationUpdate,
    ProfileOut,
    ProfileUpdate,
    SettingsOut,
    SettingsUpdate,
    TestProfileCreate,
    TestProfileOut,
    TestProfileUpdate,
)
from app.services.db_helpers import (
    delete_row,
    get_row,
    insert_row,
    list_rows,
    update_row,
)

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/me", response_model=ProfileOut)
def get_me(user: UserDep, client: UserClientDep) -> ProfileOut:
    return get_row(client, "profiles", user.id, user_id=user.id)


@router.patch("/me", response_model=ProfileOut)
def update_me(body: ProfileUpdate, user: UserDep, client: UserClientDep) -> ProfileOut:
    return update_row(client, "profiles", user.id, user.id, body.model_dump(exclude_unset=True))


@router.get("/me/settings", response_model=SettingsOut)
def get_settings_row(user: UserDep, client: UserClientDep) -> SettingsOut:
    resp = client.table("user_settings").select("*").eq("user_id", user.id).single().execute()
    if resp.data is None:
        raise HTTPException(404, "settings not found")
    return resp.data


@router.patch("/me/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate, user: UserDep, client: UserClientDep) -> SettingsOut:
    payload = {k: v for k, v in body.model_dump(exclude_unset=True).items()}
    resp = client.table("user_settings").update(payload).eq("user_id", user.id).execute()
    if not resp.data:
        raise HTTPException(404, "settings not found")
    return resp.data[0]


@router.get("/me/notifications", response_model=list[NotificationOut])
def list_notifications(
    user: UserDep, client: UserClientDep,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
) -> list[NotificationOut]:
    return list_rows(client, "notifications", user.id, limit, offset)


@router.patch("/me/notifications/{notif_id}", response_model=NotificationOut)
def update_notification(notif_id: UUID, body: NotificationUpdate, user: UserDep, client: UserClientDep) -> NotificationOut:
    return update_row(client, "notifications", str(notif_id), user.id, {"read": body.read})


# ---- Test profiles ----

@router.get("/me/test-profiles", response_model=list[TestProfileOut])
def list_test_profiles(user: UserDep, client: UserClientDep) -> list[TestProfileOut]:
    return list_rows(client, "test_profiles", user.id, limit=200)


@router.post("/me/test-profiles", response_model=TestProfileOut, status_code=201)
def create_test_profile(body: TestProfileCreate, user: UserDep, client: UserClientDep) -> TestProfileOut:
    return insert_row(client, "test_profiles", {**body.model_dump(), "user_id": user.id})


@router.patch("/me/test-profiles/{pid}", response_model=TestProfileOut)
def update_test_profile(pid: UUID, body: TestProfileUpdate, user: UserDep, client: UserClientDep) -> TestProfileOut:
    return update_row(client, "test_profiles", str(pid), user.id, body.model_dump(exclude_unset=True))


@router.delete("/me/test-profiles/{pid}", status_code=204, response_model=None)
def delete_test_profile(pid: UUID, user: UserDep, client: UserClientDep) -> None:
    delete_row(client, "test_profiles", str(pid), user.id)
