"""Allowed automation domains: read for all users, write for admins."""
from __future__ import annotations

import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import ServiceDep, UserDep
from app.core.security import get_admin_user
from app.schemas.automation import AllowedDomainCreate, AllowedDomainOut
from app.services.db_helpers import insert_row

router = APIRouter(prefix="/domains", tags=["allowed-domains"])

_DOMAIN_RE = re.compile(r"^(localhost|127\.0\.0\.1|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,})$", re.I)


@router.get("", response_model=list[AllowedDomainOut])
def list_domains(user: UserDep, service: ServiceDep) -> list[AllowedDomainOut]:
    resp = service.table("allowed_domains").select("*").order("domain").execute()
    return resp.data or []


@router.post("", response_model=AllowedDomainOut, status_code=201,
             dependencies=[Depends(get_admin_user)])
def add_domain(body: AllowedDomainCreate, service: ServiceDep) -> AllowedDomainOut:
    domain = body.domain.strip().lower()
    if not _DOMAIN_RE.match(domain):
        raise HTTPException(422, f"Invalid domain: {body.domain}")
    return insert_row(service, "allowed_domains", {"domain": domain, "enabled": body.enabled})


@router.delete("/{domain_id}", status_code=204, response_model=None, dependencies=[Depends(get_admin_user)])
def remove_domain(domain_id: UUID, service: ServiceDep) -> None:
    service.table("allowed_domains").delete().eq("id", str(domain_id)).execute()
