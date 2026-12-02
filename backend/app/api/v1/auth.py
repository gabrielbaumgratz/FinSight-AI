"""Rotas de autenticação. Refresh token só em cookie HttpOnly."""

from fastapi import APIRouter, Cookie, Depends, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.errors import AuthenticationError
from app.core.ratelimit import RateLimit
from app.schemas.auth import (
    LoginRequest,
    MembershipOut,
    MeResponse,
    OrganizationOut,
    RegisterRequest,
    TokenResponse,
)
from app.services import auth as auth_service
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])
# Limite estrito só onde há credenciais (força bruta); refresh e /me seguem o limite padrão,
# senão recarregar a página algumas vezes derrubaria a sessão.
CREDENTIALS_LIMIT = [Depends(RateLimit("auth"))]
DEFAULT_LIMIT = [Depends(RateLimit("default"))]
REFRESH_COOKIE = "finsight_refresh"


def _set_refresh_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        httponly=True,
        secure=s.cookie_secure,
        samesite="strict",
        max_age=s.refresh_token_days * 86400,
        path=f"{s.api_prefix}/auth",
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=CREDENTIALS_LIMIT,
)
async def register(body: RegisterRequest, request: Request, response: Response, db: DbSession):
    user = await auth_service.register_user(
        db, body.email, body.password, body.full_name, body.organization_name
    )
    access, expires_in, refresh = await auth_service.issue_tokens(db, user)
    audit(db, "user.register", request=request, user_id=user.id)
    await db.commit()
    _set_refresh_cookie(response, refresh)
    return TokenResponse(access_token=access, expires_in=expires_in)


@router.post("/login", response_model=TokenResponse, dependencies=CREDENTIALS_LIMIT)
async def login(body: LoginRequest, request: Request, response: Response, db: DbSession):
    try:
        user = await auth_service.authenticate(db, body.email, body.password)
    except AuthenticationError:
        audit(db, "user.login_failed", request=request)
        await db.commit()
        raise
    access, expires_in, refresh = await auth_service.issue_tokens(db, user)
    audit(db, "user.login", request=request, user_id=user.id)
    await db.commit()
    _set_refresh_cookie(response, refresh)
    return TokenResponse(access_token=access, expires_in=expires_in)


@router.post("/refresh", response_model=TokenResponse, dependencies=DEFAULT_LIMIT)
async def refresh(response: Response, db: DbSession, finsight_refresh: str | None = Cookie(default=None)):
    if not finsight_refresh:
        raise AuthenticationError("Missing refresh token")
    _, access, expires_in, new_refresh = await auth_service.rotate_refresh(db, finsight_refresh)
    await db.commit()
    _set_refresh_cookie(response, new_refresh)
    return TokenResponse(access_token=access, expires_in=expires_in)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=DEFAULT_LIMIT)
async def logout(response: Response, db: DbSession, finsight_refresh: str | None = Cookie(default=None)):
    if finsight_refresh:
        await auth_service.revoke_refresh(db, finsight_refresh)
        await db.commit()
    response.delete_cookie(REFRESH_COOKIE, path=f"{get_settings().api_prefix}/auth")


@router.get("/me", response_model=MeResponse, dependencies=DEFAULT_LIMIT)
async def me(user: CurrentUser):
    return MeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        memberships=[
            MembershipOut(organization=OrganizationOut.model_validate(m.organization), role=m.role)
            for m in user.memberships
        ],
    )
