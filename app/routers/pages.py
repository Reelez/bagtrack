"""HTML page routes (ADR-0005).

Each page is a static shell served from `app/static/pages`; it holds no data and
no business logic. Data comes from `/api/v1` and authorization stays in the API,
so the shells can be served without authentication. Session handling and the
portal guards run in the browser. The routes are excluded from
the OpenAPI schema so the documented contract stays equal to `docs/specs/api.md`.
"""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
PAGES_DIR = STATIC_DIR / "pages"

# Page route -> HTML file under app/static/pages. Two portals share the app
# (ADR-0008): the public one for passengers and the admin one for agents and
# supervisors. Role separation in the UI is a convenience; the API enforces roles.
PUBLIC_PAGES: dict[str, str] = {
    "/": "index.html",
    "/login": "login.html",
    "/register": "register.html",
    "/notifications": "notifications.html",
    "/passenger/bags": "passenger/bags.html",
    "/passenger/bags/view": "passenger/bag-detail.html",
    "/passenger/claims/new": "passenger/claim-new.html",
    "/passenger/claims": "passenger/claims.html",
    "/passenger/claims/view": "passenger/claim-detail.html",
}

ADMIN_PAGES: dict[str, str] = {
    "/admin": "admin/index.html",
    "/admin/login": "admin/login.html",
    "/admin/dashboard": "admin/dashboard.html",
    "/admin/bags": "admin/bags.html",
    "/admin/bags/new": "admin/bag-new.html",
    "/admin/bags/view": "admin/bag-detail.html",
    "/admin/claims": "admin/claims.html",
    "/admin/claims/view": "admin/claim-detail.html",
    "/admin/notifications": "admin/notifications.html",
}

PAGE_FILES: dict[str, str] = {**PUBLIC_PAGES, **ADMIN_PAGES}

# URLs of the previous single-portal layout -> their admin equivalent.
LEGACY_REDIRECTS: dict[str, str] = {
    "/staff/bags": "/admin/bags",
    "/staff/bags/new": "/admin/bags/new",
    "/staff/bags/view": "/admin/bags/view",
    "/staff/claims": "/admin/claims",
    "/staff/claims/view": "/admin/claims/view",
    "/supervisor/dashboard": "/admin/dashboard",
}

router = APIRouter(include_in_schema=False)


def _register(route: str, filename: str) -> None:
    path = PAGES_DIR / filename

    def serve() -> FileResponse:
        return FileResponse(path, media_type="text/html")

    router.add_api_route(route, serve, methods=["GET"], name=f"page:{route}")


def _register_redirect(old: str, new: str) -> None:
    def redirect(request: Request) -> RedirectResponse:
        target = f"{new}?{request.url.query}" if request.url.query else new
        return RedirectResponse(url=target, status_code=308)

    router.add_api_route(old, redirect, methods=["GET"], name=f"redirect:{old}")


for _route, _filename in PAGE_FILES.items():
    _register(_route, _filename)

for _old, _new in LEGACY_REDIRECTS.items():
    _register_redirect(_old, _new)
