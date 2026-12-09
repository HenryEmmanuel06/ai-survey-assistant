"""Thin helpers around Supabase PostgREST calls with consistent ownership checks."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from postgrest.exceptions import APIError


def list_rows(client, table: str, user_id: str, limit: int = 50, offset: int = 0,  # noqa: ANN001
              order: str = "created_at", desc: bool = True, filters: dict | None = None) -> list[dict]:
    q = client.table(table).select("*").eq("user_id", user_id)
    for col, val in (filters or {}).items():
        q = q.eq(col, val)
    resp = q.order(order, desc=desc).range(offset, offset + limit - 1).execute()
    return resp.data or []


def get_row(client, table: str, row_id: str, user_id: str) -> dict:  # noqa: ANN001
    resp = (
        client.table(table).select("*")
        .eq("id", row_id).eq("user_id", user_id)
        .maybe_single().execute()
    )
    if resp.data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{table} row not found")
    return resp.data


def insert_row(client, table: str, data: dict) -> dict:  # noqa: ANN001
    try:
        resp = client.table(table).insert(data).execute()
    except APIError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return (resp.data or [{}])[0]


def update_row(client, table: str, row_id: str, user_id: str, data: dict) -> dict:  # noqa: ANN001
    payload = {k: v for k, v in data.items() if v is not None}
    if not payload:
        return get_row(client, table, row_id, user_id)
    resp = (
        client.table(table).update(payload)
        .eq("id", row_id).eq("user_id", user_id)
        .execute()
    )
    if not resp.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{table} row not found")
    return resp.data[0]


def delete_row(client, table: str, row_id: str, user_id: str) -> None:  # noqa: ANN001
    resp = (
        client.table(table).delete()
        .eq("id", row_id).eq("user_id", user_id)
        .execute()
    )
    if not resp.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{table} row not found")


def count_rows(client, table: str, user_id: str, filters: dict | None = None) -> int:  # noqa: ANN001
    q = client.table(table).select("id", count="exact").eq("user_id", user_id)
    for col, val in (filters or {}).items():
        q = q.eq(col, val)
    resp = q.execute()
    return resp.count or 0


def sum_column(client, table: str, user_id: str, column: str, filters: dict | None = None) -> float:  # noqa: ANN001
    q = client.table(table).select(column).eq("user_id", user_id)
    for col, val in (filters or {}).items():
        q = q.eq(col, val)
    resp = q.execute()
    return float(sum(r.get(column) or 0 for r in (resp.data or [])))


def any_rows(client, table: str, user_id: str, filters: dict | None = None) -> list[dict[str, Any]]:  # noqa: ANN001
    q = client.table(table).select("*").eq("user_id", user_id)
    for col, val in (filters or {}).items():
        q = q.eq(col, val)
    return q.execute().data or []
