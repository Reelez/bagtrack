"""FastAPI application factory."""

from fastapi import FastAPI, Request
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
)
from app.routers import auth, bags, claims, dashboard, health, notifications, pages

API_PREFIX = "/api/v1"

# Domain exception to HTTP status mapping (ADR-0003).
_STATUS_BY_ERROR: dict[type[DomainError], int] = {
    AuthenticationError: 401,
    NotFoundError: 404,
    ConflictError: 409,
    BusinessRuleError: 422,
    PermissionDeniedError: 403,
}


def _handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
    status_code = _STATUS_BY_ERROR.get(type(exc), 400)
    headers = (
        {"WWW-Authenticate": "Bearer"} if isinstance(exc, AuthenticationError) else None
    )
    return JSONResponse(
        status_code=status_code, content={"detail": exc.message}, headers=headers
    )


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    app = FastAPI(title=get_settings().app_name, version="0.1.0")
    app.add_exception_handler(DomainError, _handle_domain_error)
    app.include_router(health.router)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(bags.router, prefix=API_PREFIX)
    app.include_router(claims.router, prefix=API_PREFIX)
    app.include_router(notifications.router, prefix=API_PREFIX)
    app.include_router(dashboard.router, prefix=API_PREFIX)
    app.mount("/static", StaticFiles(directory=pages.STATIC_DIR), name="static")
    app.include_router(pages.router)
    return app


app = create_app()
