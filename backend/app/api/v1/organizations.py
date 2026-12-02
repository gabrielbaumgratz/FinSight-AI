"""Organizações e membros."""

import uuid

from fastapi import APIRouter, Request, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession, get_org_context
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.models import Organization, OrganizationMembership, User
from app.models.enums import Role
from app.schemas.auth import (
    MemberAdd,
    MemberOut,
    MemberUpdate,
    OrganizationCreate,
    OrganizationOut,
    UserOut,
)
from app.services.audit import audit
from app.services.auth import create_organization

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("", response_model=list[OrganizationOut])
async def list_organizations(user: CurrentUser):
    return [m.organization for m in user.memberships]


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
async def create(body: OrganizationCreate, request: Request, user: CurrentUser, db: DbSession):
    org = await create_organization(db, body.name, user)
    audit(db, "organization.create", request=request, organization_id=org.id, user_id=user.id)
    await db.commit()
    return org


async def _ctx(request: Request, org_id: uuid.UUID, user: User, db, minimum: Role):
    ctx = await get_org_context(request, user, db, org_id)
    ctx.require(minimum)
    return ctx


@router.get("/{org_id}/members", response_model=list[MemberOut])
async def list_members(org_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession):
    await _ctx(request, org_id, user, db, Role.VIEWER)
    rows = await db.scalars(
        select(OrganizationMembership)
        .options(selectinload(OrganizationMembership.user))
        .where(OrganizationMembership.organization_id == org_id)
    )
    return [MemberOut(user=UserOut.model_validate(m.user), role=m.role) for m in rows]


@router.post("/{org_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
async def add_member(org_id: uuid.UUID, body: MemberAdd, request: Request, user: CurrentUser, db: DbSession):
    ctx = await _ctx(request, org_id, user, db, Role.ADMIN)
    if body.role == Role.OWNER and ctx.role != Role.OWNER:
        raise PermissionDeniedError("Only owners can add owners")
    target = await db.scalar(select(User).where(User.email == body.email.lower()))
    if target is None:
        raise NotFoundError("No user with this email")
    exists = await db.scalar(
        select(OrganizationMembership.id).where(
            OrganizationMembership.organization_id == org_id, OrganizationMembership.user_id == target.id
        )
    )
    if exists:
        raise ConflictError("User is already a member")
    db.add(OrganizationMembership(organization_id=org_id, user_id=target.id, role=body.role))
    audit(
        db,
        "member.add",
        request=request,
        organization_id=org_id,
        user_id=user.id,
        resource_type="user",
        resource_id=target.id,
        role=body.role.value,
    )
    await db.commit()
    return MemberOut(user=UserOut.model_validate(target), role=body.role)


async def _membership(db, org_id: uuid.UUID, user_id: uuid.UUID) -> OrganizationMembership:
    m = await db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == org_id, OrganizationMembership.user_id == user_id
        )
    )
    if m is None:
        raise NotFoundError("Member not found")
    return m


@router.patch("/{org_id}/members/{user_id}", response_model=MemberOut)
async def update_member(
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    body: MemberUpdate,
    request: Request,
    user: CurrentUser,
    db: DbSession,
):
    ctx = await _ctx(request, org_id, user, db, Role.ADMIN)
    m = await _membership(db, org_id, user_id)
    if Role.OWNER in (m.role, body.role) and ctx.role != Role.OWNER:
        raise PermissionDeniedError("Only owners can change owner roles")
    m.role = body.role
    audit(
        db,
        "member.update",
        request=request,
        organization_id=org_id,
        user_id=user.id,
        resource_type="user",
        resource_id=user_id,
        role=body.role.value,
    )
    await db.commit()
    target = await db.get(User, user_id)
    return MemberOut(user=UserOut.model_validate(target), role=m.role)


@router.delete("/{org_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    org_id: uuid.UUID, user_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession
):
    ctx = await _ctx(request, org_id, user, db, Role.ADMIN)
    m = await _membership(db, org_id, user_id)
    if m.role == Role.OWNER:
        owners = await db.scalars(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org_id, OrganizationMembership.role == Role.OWNER
            )
        )
        if ctx.role != Role.OWNER or len(owners.all()) <= 1:
            raise PermissionDeniedError("Cannot remove the last owner")
    await db.delete(m)
    audit(
        db,
        "member.remove",
        request=request,
        organization_id=org_id,
        user_id=user.id,
        resource_type="user",
        resource_id=user_id,
    )
    await db.commit()


@router.get("/{org_id}", response_model=OrganizationOut)
async def get_org(org_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession):
    await _ctx(request, org_id, user, db, Role.VIEWER)
    return await db.get(Organization, org_id)
