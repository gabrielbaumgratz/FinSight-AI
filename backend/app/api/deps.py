"""Dependências de autenticação e de contexto de organização (tenant)."""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError, NotFoundError, PermissionDeniedError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import OrganizationMembership, User
from app.models.enums import Role

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(request: Request, db: DbSession) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise AuthenticationError()
    user_id = decode_access_token(auth[7:].strip())
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or inactive")
    request.state.user_id = str(user.id)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@dataclass(frozen=True, slots=True)
class OrgContext:
    """Contexto autenticado do tenant. organization_id NUNCA vem do corpo da requisição."""

    organization_id: uuid.UUID
    user: User
    role: Role

    def require(self, minimum: Role) -> None:
        if self.role.rank < minimum.rank:
            raise PermissionDeniedError(f"Requires role '{minimum.value}' or higher")


async def get_org_context(
    request: Request,
    user: CurrentUser,
    db: DbSession,
    x_organization_id: Annotated[uuid.UUID | None, Header()] = None,
) -> OrgContext:
    if x_organization_id is None:
        raise PermissionDeniedError("X-Organization-ID header is required")
    membership = await db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == x_organization_id,
            OrganizationMembership.user_id == user.id,
        )
    )
    if membership is None:
        # 404 em vez de 403: não revela a existência de organizações alheias.
        raise NotFoundError("Organization not found")
    request.state.organization_id = str(x_organization_id)
    return OrgContext(organization_id=x_organization_id, user=user, role=membership.role)


Org = Annotated[OrgContext, Depends(get_org_context)]


def require_role(minimum: Role):
    async def _dep(ctx: Org) -> OrgContext:
        ctx.require(minimum)
        return ctx

    return Depends(_dep)
