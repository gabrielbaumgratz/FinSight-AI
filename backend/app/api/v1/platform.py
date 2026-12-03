"""Settings de IA, preferências, dashboard e auditoria."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, Org, require_role
from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.ratelimit import RateLimit
from app.core.security import verify_password
from app.models import AuditLog, Conversation, Document, ProcessingJob, UserPreferences
from app.models.enums import JobStatus, Role
from app.schemas.research import AISettingsOut, AISettingsUpdate, ProviderInfo
from app.services.ai_settings import get_ai_settings, provider_catalog, update_ai_settings
from app.services.audit import audit
from app.services.credentials import (
    delete_credential,
    load_credential,
    save_credential,
    stored_rows,
)

router = APIRouter(tags=["platform"])


@router.get("/settings/providers", response_model=list[ProviderInfo])
async def providers(ctx: Org, db: DbSession):
    return provider_catalog(await stored_rows(db, ctx.organization_id))


class CredentialIn(BaseModel):
    api_key: str | None = Field(default=None, max_length=1000)
    base_url: str | None = Field(default=None, max_length=500)


class RevealIn(BaseModel):
    password: str = Field(max_length=200)


class RevealOut(BaseModel):
    api_key: str


@router.put("/settings/credentials/{provider}", response_model=list[ProviderInfo])
async def put_credential(
    provider: str,
    body: CredentialIn,
    request: Request,
    db: DbSession,
    ctx: Annotated[Org, require_role(Role.ADMIN)],
):
    await save_credential(db, ctx.organization_id, ctx.user.id, provider, body.api_key, body.base_url)
    audit(
        db,
        "settings.credential_save",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        provider=provider,
        key_changed=bool(body.api_key and body.api_key.strip()),
    )
    await db.commit()
    return provider_catalog(await stored_rows(db, ctx.organization_id))


@router.delete("/settings/credentials/{provider}", response_model=list[ProviderInfo])
async def remove_credential(
    provider: str, request: Request, db: DbSession, ctx: Annotated[Org, require_role(Role.ADMIN)]
):
    await delete_credential(db, ctx.organization_id, provider)
    audit(
        db,
        "settings.credential_delete",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        provider=provider,
    )
    await db.commit()
    return provider_catalog(await stored_rows(db, ctx.organization_id))


@router.post(
    "/settings/credentials/{provider}/reveal",
    response_model=RevealOut,
    dependencies=[Depends(RateLimit("auth"))],
    status_code=status.HTTP_200_OK,
)
async def reveal_credential(
    provider: str,
    body: RevealIn,
    request: Request,
    db: DbSession,
    ctx: Annotated[Org, require_role(Role.ADMIN)],
):
    """Mostra a chave salva só depois de conferir a senha do usuário. Toda tentativa é auditada."""
    ok = verify_password(body.password, ctx.user.password_hash)
    audit(
        db,
        "settings.credential_reveal" if ok else "settings.credential_reveal_denied",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        provider=provider,
    )
    await db.commit()
    if not ok:
        raise PermissionDeniedError("Incorrect password")
    cred = await load_credential(db, ctx.organization_id, provider)
    if cred is None or not cred.api_key:
        raise NotFoundError("No saved key for this provider")
    return RevealOut(api_key=cred.api_key)


@router.get("/settings/ai", response_model=AISettingsOut)
async def get_settings_ai(ctx: Org, db: DbSession):
    return await get_ai_settings(db, ctx.organization_id)


@router.put("/settings/ai", response_model=AISettingsOut)
async def put_settings_ai(
    body: AISettingsUpdate, request: Request, db: DbSession, ctx: Annotated[Org, require_role(Role.ADMIN)]
):
    out = await update_ai_settings(db, ctx.organization_id, ctx.user.id, body)
    audit(
        db,
        "settings.ai_update",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        llm=f"{out.llm_provider}/{out.llm_model}",
        embedding=f"{out.embedding_provider}/{out.embedding_model}",
        reranker=out.reranker,
    )
    await db.commit()
    return out


class Preferences(BaseModel):
    theme: str = Field(default="system", pattern="^(system|light|dark)$")


@router.get("/users/me/preferences", response_model=Preferences)
async def get_prefs(user: CurrentUser, db: DbSession):
    prefs = await db.get(UserPreferences, user.id)
    return Preferences(theme=prefs.theme if prefs else "system")


@router.put("/users/me/preferences", response_model=Preferences)
async def put_prefs(body: Preferences, user: CurrentUser, db: DbSession):
    prefs = await db.get(UserPreferences, user.id)
    if prefs is None:
        prefs = UserPreferences(user_id=user.id, preferences={})
        db.add(prefs)
    prefs.theme = body.theme
    await db.commit()
    return body


@router.get("/dashboard/summary")
async def dashboard(ctx: Org, db: DbSession):
    org = ctx.organization_id
    by_status = dict(
        (
            await db.execute(
                select(Document.status, func.count())
                .where(Document.organization_id == org, Document.deleted_at.is_(None))
                .group_by(Document.status)
            )
        ).all()
    )
    recent_docs = list(
        (
            await db.scalars(
                select(Document)
                .where(Document.organization_id == org, Document.deleted_at.is_(None))
                .order_by(Document.created_at.desc())
                .limit(6)
            )
        ).unique()
    )
    recent_convs = list(
        await db.scalars(
            select(Conversation)
            .where(
                Conversation.organization_id == org,
                Conversation.user_id == ctx.user.id,
                Conversation.archived_at.is_(None),
            )
            .order_by(Conversation.updated_at.desc())
            .limit(6)
        )
    )
    activity = list(
        await db.scalars(
            select(AuditLog)
            .where(AuditLog.organization_id == org)
            .order_by(AuditLog.created_at.desc())
            .limit(10)
        )
    )
    active_jobs = await db.scalar(
        select(func.count())
        .select_from(ProcessingJob)
        .where(
            ProcessingJob.organization_id == org,
            ProcessingJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
        )
    )
    return {
        "documents": {
            "total": sum(by_status.values()),
            "by_status": {k.value: v for k, v in by_status.items()},
        },
        "active_jobs": active_jobs,
        "recent_documents": [
            {
                "id": d.id,
                "title": d.title,
                "status": d.status,
                "company": d.company.name if d.company else None,
                "fiscal_year": d.fiscal_year,
                "created_at": d.created_at,
            }
            for d in recent_docs
        ],
        "recent_conversations": [
            {"id": c.id, "title": c.title, "updated_at": c.updated_at} for c in recent_convs
        ],
        "recent_activity": [
            {
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "created_at": a.created_at,
            }
            for a in activity
        ],
    }


@router.get("/audit-logs")
async def audit_logs(
    db: DbSession, ctx: Annotated[Org, require_role(Role.ADMIN)], limit: int = Query(default=50, le=200)
):
    rows = await db.scalars(
        select(AuditLog)
        .where(AuditLog.organization_id == ctx.organization_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "id": a.id,
            "action": a.action,
            "user_id": a.user_id,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "ip": str(a.ip) if a.ip else None,
            "details": a.details,
            "created_at": a.created_at,
        }
        for a in rows
    ]
