"""Rate limiting em janela fixa por usuário (ou IP quando anônimo)."""

import time

from fastapi import Request

from app.core.cache import get_store
from app.core.config import get_settings
from app.core.errors import AppError, RateLimitedError
from app.core.security import decode_access_token

_UNITS = {"second": 1, "minute": 60, "hour": 3600}


def parse_rate(rate: str) -> tuple[int, int]:
    count, unit = rate.split("/")
    return int(count), _UNITS[unit.strip().rstrip("s")]


def _identity(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        try:
            return f"user:{decode_access_token(auth[7:])}"
        except AppError:
            pass
    return f"ip:{request.client.host if request.client else 'unknown'}"


class RateLimit:
    """Dependência FastAPI: `Depends(RateLimit("auth"))`."""

    def __init__(self, scope: str) -> None:
        self.scope = scope

    async def __call__(self, request: Request) -> None:
        settings = get_settings()
        if settings.environment == "test" and not request.headers.get("x-test-rate-limit"):
            return
        rate = getattr(settings, f"rate_limit_{self.scope}", settings.rate_limit_default)
        limit, window = parse_rate(rate)
        identity = _identity(request)
        bucket = int(time.time() // window)
        key = f"rl:{self.scope}:{identity}:{bucket}"
        count = await get_store().incr_window(key, window)
        if count > limit:
            retry_after = window - int(time.time()) % window
            raise RateLimitedError(f"Rate limit of {rate} exceeded", retry_after=retry_after)
