"""HTML page routes (ADR-0005).

Each page is a static shell served from `app/static/pages`; it holds no data and
no business logic. Data comes from `/api/v1` and authorization stays in the API,
so the shells can be served without authentication. The routes are excluded from
the OpenAPI schema so the documented contract stays equal to `docs/specs/api.md`.
"""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
PAGES_DIR = STATIC_DIR / "pages"

# Page route -> HTML file under app/static/pages.
PAGE_FILES: dict[str, str] = {
    "/login": "login.html",
    "/register": "register.html",
    "/notifications": "notifications.html",
    "/passenger/bags": "passenger/bags.html",
    "/passenger/bags/view": "passenger/bag-detail.html",
    "/passenger/claims/new": "passenger/claim-new.html",
    "/passenger/claims": "passenger/claims.html",
    "/passenger/claims/view": "passenger/claim-detail.html",
    "/staff/bags": "staff/bags.html",
    "/staff/bags/new": "staff/bag-new.html",
    "/staff/bags/view": "staff/bag-detail.html",
    "/staff/claims": "staff/claims.html",
    "/staff/claims/view": "staff/claim-detail.html",
    "/supervisor/dashboard": "supervisor/dashboard.html",
}

router = APIRouter(include_in_schema=False)


@router.get("/")
def index() -> RedirectResponse:
    return RedirectResponse(url="/login")


def _register(route: str, filename: str) -> None:
    path = PAGES_DIR / filename

    def serve() -> FileResponse:
        return FileResponse(path, media_type="text/html")

    router.add_api_route(route, serve, methods=["GET"], name=f"page:{route}")


for _route, _filename in PAGE_FILES.items():
    _register(_route, _filename)
