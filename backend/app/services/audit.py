"""Registro de auditoria (append-only)."""

import uuid

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


def audit(
    db: AsyncSession,
    action: str,
    *,
    request: Request | None = None,
    organization_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    resource_type: str | None = None,
    resource_id: object | None = None,
    **details: object,
) -> None:
    """Adiciona o log na sessão; o commit acontece junto com a operação auditada."""
    db.add(
        AuditLog(
            organization_id=organization_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id is not None else None,
            ip=request.client.host if request and request.client else None,
            user_agent=(request.headers.get("user-agent") or "")[:300] if request else None,
            details={k: v for k, v in details.items() if v is not None},
        )
    )
