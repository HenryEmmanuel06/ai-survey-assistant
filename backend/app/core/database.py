"""Supabase client helpers.

Two access modes:
- service client (bypasses RLS) — used by workers and for operations where the
  backend enforces user_id scoping itself. All queries must still filter on
  user_id explicitly; the service key is never exposed to clients.
- user-scoped client — a PostgREST request authenticated with the caller's JWT
  so Postgres RLS policies also apply.
"""
from __future__ import annotations

from supabase import Client, create_client

from app.core.config import get_settings

_service_client: Client | None = None


def get_service_client() -> Client:
    """Supabase client using the service-role key. Server-side only."""
    global _service_client
    if _service_client is None:
        s = get_settings()
        _service_client = create_client(s.supabase_url, s.supabase_service_role_key)
    return _service_client


def get_user_client(access_token: str) -> Client:
    """Supabase client authenticated as the end user (RLS enforced by Postgres)."""
    s = get_settings()
    client = create_client(s.supabase_url, s.supabase_anon_key)
    client.postgrest.auth(access_token)
    return client
