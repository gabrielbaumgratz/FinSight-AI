"""Exceções de domínio e tradução centralizada para RFC 9457 (application/problem+json)."""

from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = structlog.get_logger(__name__)
ERROR_BASE = "https://finsight.dev/errors/"


class AppError(Exception):
    status_code = 400
    code = "bad-request"
    title = "Bad request"

    def __init__(self, detail: str | None = None, **extra: Any) -> None:
        super().__init__(detail or self.title)
        self.detail = detail or self.title
        self.extra = extra


class NotFoundError(AppError):
    status_code, code, title = 404, "not-found", "Resource not found"


class ConflictError(AppError):
    status_code, code, title = 409, "conflict", "Conflict"


class AuthenticationError(AppError):
    status_code, code, title = 401, "unauthenticated", "Authentication required"


class PermissionDeniedError(AppError):
    status_code, code, title = 403, "forbidden", "Permission denied"


class ValidationFailedError(AppError):
    status_code, code, title = 422, "validation-failed", "Validation failed"


class PayloadTooLargeError(AppError):
    status_code, code, title = 413, "payload-too-large", "Payload too large"


class RateLimitedError(AppError):
    status_code, code, title = 429, "rate-limited", "Too many requests"


class ProviderError(AppError):
    """Falha de provedor externo (LLM, embeddings). Nunca é mascarada com resultado falso."""

    status_code, code, title = 502, "provider-error", "AI provider error"


class ProviderNotConfiguredError(AppError):
    status_code, code, title = 503, "provider-not-configured", "AI provider not configured"


def _problem(request: Request, status: int, code: str, title: str, detail: str, **extra: Any):
    body = {
        "type": ERROR_BASE + code,
        "title": title,
        "status": status,
        "detail": detail,
        "request_id": getattr(request.state, "request_id", None),
        **extra,
    }
    headers = {}
    if status == 429 and "retry_after" in extra:
        headers["Retry-After"] = str(extra["retry_after"])
    return JSONResponse(body, status_code=status, media_type="application/problem+json", headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return _problem(request, exc.status_code, exc.code, exc.title, exc.detail, **exc.extra)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        errors = [
            {"loc": list(e.get("loc", [])), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()
        ]
        return _problem(
            request, 422, "validation-failed", "Validation failed", "Request validation failed", errors=errors
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        return _problem(request, exc.status_code, "http-error", str(exc.detail), str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled_error", path=request.url.path)
        return _problem(
            request, 500, "internal-error", "Internal server error", "An unexpected error occurred"
        )
