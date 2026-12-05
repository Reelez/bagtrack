"""FastAPI application factory."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
)
from app.routers import health

# Domain exception to HTTP status mapping (ADR-0003).
_STATUS_BY_ERROR: dict[type[DomainError], int] = {
    NotFoundError: 404,
    ConflictError: 409,
    BusinessRuleError: 422,
    PermissionDeniedError: 403,
}


def _handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
    status_code = _STATUS_BY_ERROR.get(type(exc), 400)
    return JSONResponse(status_code=status_code, content={"detail": exc.message})


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    app = FastAPI(title=get_settings().app_name, version="0.1.0")
    app.add_exception_handler(DomainError, _handle_domain_error)
    # Business routers will be mounted under /api/v1 in later issues.
    app.include_router(health.router)
    return app


app = create_app()
