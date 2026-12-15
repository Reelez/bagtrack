"""FastAPI application factory."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.exceptions import (
    AuthenticationError,
    BusinessRuleError,
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
)
from app.routers import (
    auth,
    bags,
    claims,
    dashboard,
    health,
    notifications,
    pages,
    tickets,
    tracking,
)

API_PREFIX = "/api/v1"

# Domain exception to HTTP status mapping (ADR-0003).
_STATUS_BY_ERROR: dict[type[DomainError], int] = {
    AuthenticationError: 401,
    NotFoundError: 404,
    ConflictError: 409,
    BusinessRuleError: 422,
    PermissionDeniedError: 403,
    RateLimitedError: 429,
}


def _handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
    status_code = _STATUS_BY_ERROR.get(type(exc), 400)
    headers: dict[str, str] | None = None
    if isinstance(exc, AuthenticationError):
        headers = {"WWW-Authenticate": "Bearer"}
    elif isinstance(exc, RateLimitedError):
        headers = {"Retry-After": str(exc.retry_after)}
    return JSONResponse(
        status_code=status_code, content={"detail": exc.message}, headers=headers
    )


# Routes whose 422 body must not repeat what the client typed (ID document, password).
_SENSITIVE_INPUT_PATHS = (
    f"{API_PREFIX}/tracking/lookup",
    f"{API_PREFIX}/tracking/lookup-by-flight",
    f"{API_PREFIX}/auth/login",
)


async def _handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """FastAPI's 422 body; credential routes never echo what the client typed.

    The standard body repeats the offending input, which on the public lookup is the
    ID document and on the staff login the password, so `input` and `ctx` are removed
    there (ADR-0009).
    """
    errors = jsonable_encoder(exc.errors())
    if request.url.path in _SENSITIVE_INPUT_PATHS:
        errors = [
            {key: value for key, value in error.items() if key not in ("input", "ctx")}
            for error in errors
        ]
    return JSONResponse(status_code=422, content={"detail": errors})


def _is_private_path(path: str) -> bool:
    """Page shells and API responses must never be cached (/static and /health may)."""
    return (
        path.startswith(f"{API_PREFIX}/")
        or path in pages.PAGE_FILES
        or path in pages.LEGACY_REDIRECTS
        or path in pages.REMOVED_PAGE_REDIRECTS
    )


async def _no_store_for_private(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    if _is_private_path(request.url.path):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    elif request.url.path.startswith("/static/"):
        # Cacheable, but always revalidated (ETag): a normal reload gets new CSS and JS.
        response.headers["Cache-Control"] = "no-cache"
    return response


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    app = FastAPI(title=get_settings().app_name, version="0.1.0")
    app.add_exception_handler(DomainError, _handle_domain_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.middleware("http")(_no_store_for_private)
    app.include_router(health.router)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(tickets.router, prefix=API_PREFIX)
    app.include_router(tracking.router, prefix=API_PREFIX)
    app.include_router(bags.router, prefix=API_PREFIX)
    app.include_router(claims.router, prefix=API_PREFIX)
    app.include_router(notifications.router, prefix=API_PREFIX)
    app.include_router(dashboard.router, prefix=API_PREFIX)
    app.mount("/static", StaticFiles(directory=pages.STATIC_DIR), name="static")
    app.include_router(pages.router)
    return app


app = create_app()
