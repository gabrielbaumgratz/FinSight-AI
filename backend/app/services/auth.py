"""Casos de uso de autenticação: registro, login e rotação de refresh tokens."""

import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AuthenticationError, ConflictError
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    verify_password,
)
from app.database.base import uuid7
from app.models import Organization, OrganizationMembership, RefreshToken, User
from app.models.enums import Role


def slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "org"
    return f"{base}-{secrets.token_hex(3)}"


async def create_organization(db: AsyncSession, name: str, owner: User) -> Organization:
    org = Organization(name=name, slug=slugify(name))
    db.add(org)
    await db.flush()
    db.add(OrganizationMembership(organization_id=org.id, user_id=owner.id, role=Role.OWNER))
    return org


async def register_user(
    db: AsyncSession, email: str, password: str, full_name: str, organization_name: str | None
) -> User:
    email = email.lower()
    if await db.scalar(select(User.id).where(User.email == email)):
        raise ConflictError("Email already registered")
    user = User(email=email, password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    await db.flush()
    await create_organization(db, organization_name or f"{full_name}'s workspace", user)
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        verify_password(password, DUMMY_HASH)  # tempo constante contra enumeração de e-mails
        raise AuthenticationError("Invalid email or password")
    if not verify_password(password, user.password_hash) or not user.is_active:
        raise AuthenticationError("Invalid email or password")
    user.last_login_at = datetime.now(UTC)
    return user


async def issue_tokens(
    db: AsyncSession, user: User, family_id: uuid.UUID | None = None
) -> tuple[str, int, str]:
    access, expires_in = create_access_token(user.id)
    refresh = new_refresh_token()
    now = datetime.now(UTC)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            family_id=family_id or uuid7(),
            expires_at=now + timedelta(days=get_settings().refresh_token_days),
            created_at=now,
        )
    )
    return access, expires_in, refresh


async def rotate_refresh(db: AsyncSession, refresh: str) -> tuple[User, str, int, str]:
    token = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh)))
    now = datetime.now(UTC)
    if token is None:
        raise AuthenticationError("Invalid refresh token")
    if token.revoked_at is not None:
        leeway = get_settings().refresh_reuse_leeway_seconds
        if (now - token.revoked_at).total_seconds() > leeway:
            # Reuso de token já rotacionado fora da janela de corrida => possível roubo.
            await revoke_family(db, token.family_id)
            await db.commit()
            raise AuthenticationError("Refresh token reuse detected")
        # Dentro da janela: duas requisições legítimas com o mesmo cookie; segue rotacionando.
    if token.expires_at < now:
        raise AuthenticationError("Refresh token expired")
    if token.revoked_at is None:
        token.revoked_at = now
    user = await db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User inactive")
    access, expires_in, new_refresh = await issue_tokens(db, user, token.family_id)
    return user, access, expires_in, new_refresh


async def revoke_family(db: AsyncSession, family_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


async def revoke_refresh(db: AsyncSession, refresh: str) -> None:
    token = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh)))
    if token:
        await revoke_family(db, token.family_id)
