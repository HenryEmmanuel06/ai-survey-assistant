"""Pagination helpers."""
from __future__ import annotations

from fastapi import Query


def parse_page(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> tuple[int, int]:
    return limit, offset
