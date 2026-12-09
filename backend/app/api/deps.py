"""Shared FastAPI dependencies."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from supabase import Client

from app.core.database import get_service_client, get_user_client
from app.core.security import CurrentUser, get_current_user

UserDep = Annotated[CurrentUser, Depends(get_current_user)]


def user_client(user: UserDep) -> Client:
    """Supabase client scoped to the caller's JWT (RLS enforced)."""
    return get_user_client(user.token)


UserClientDep = Annotated[Client, Depends(user_client)]


def service_client() -> Client:
    return get_service_client()


ServiceDep = Annotated[Client, Depends(service_client)]
