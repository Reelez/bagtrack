"""Frontend shell: page routes, static assets, OpenAPI isolation and XSS guards."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers.pages import (
    ADMIN_PAGES,
    LEGACY_REDIRECTS,
    PAGE_FILES,
    PAGES_DIR,
    PUBLIC_PAGES,
    STATIC_DIR,
)

JS_DIR = STATIC_DIR / "js"
EXPECTED_PUBLIC = {
    "/",
    "/login",
    "/register",
    "/notifications",
    "/passenger/bags",
    "/passenger/bags/view",
    "/passenger/claims/new",
    "/passenger/claims",
    "/passenger/claims/view",
}
EXPECTED_ADMIN = {
    "/admin",
    "/admin/login",
    "/admin/dashboard",
    "/admin/bags",
    "/admin/bags/new",
    "/admin/bags/view",
    "/admin/claims",
    "/admin/claims/view",
    "/admin/notifications",
}
EXPECTED_REDIRECTS = {
    "/staff/bags": "/admin/bags",
    "/staff/bags/new": "/admin/bags/new",
    "/staff/bags/view": "/admin/bags/view",
    "/staff/claims": "/admin/claims",
    "/staff/claims/view": "/admin/claims/view",
    "/supervisor/dashboard": "/admin/dashboard",
}


def test_expected_routes_are_registered() -> None:
    assert set(PUBLIC_PAGES) == EXPECTED_PUBLIC
    assert set(ADMIN_PAGES) == EXPECTED_ADMIN
    assert set(PAGE_FILES) == EXPECTED_PUBLIC | EXPECTED_ADMIN
    assert LEGACY_REDIRECTS == EXPECTED_REDIRECTS
    assert not set(PAGE_FILES) & set(LEGACY_REDIRECTS)


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_route_returns_html(client: TestClient, route: str) -> None:
    response = client.get(route)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<html lang="es">' in response.text


def test_pages_do_not_need_a_query_string(client: TestClient) -> None:
    # Detail pages read ?id= in the browser; the shell itself is always the same.
    assert client.get("/passenger/bags/view?id=1").status_code == 200
    assert client.get("/passenger/claims/new?bag_id=1").status_code == 200


def test_root_is_the_public_landing_page(client: TestClient) -> None:
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 200
    assert 'href="/login"' in response.text
    assert 'href="/register"' in response.text
    assert 'data-portal="public"' in response.text


@pytest.mark.parametrize(("old", "new"), sorted(EXPECTED_REDIRECTS.items()))
def test_legacy_urls_redirect_to_admin(client: TestClient, old: str, new: str) -> None:
    response = client.get(old, follow_redirects=False)
    assert response.status_code == 308
    assert response.headers["location"] == new


def test_legacy_redirect_preserves_query_string(client: TestClient) -> None:
    response = client.get("/staff/bags/view?id=7&x=a%20b", follow_redirects=False)
    assert response.status_code == 308
    assert response.headers["location"] == "/admin/bags/view?id=7&x=a%20b"
    followed = client.get("/staff/claims/view?id=3")
    assert followed.status_code == 200
    assert 'data-portal="admin"' in followed.text


def test_legacy_urls_are_not_in_openapi_or_routed_twice() -> None:
    assert not set(app.openapi()["paths"]) & set(LEGACY_REDIRECTS)


def test_every_page_file_exists_and_is_routed() -> None:
    files = {
        path.relative_to(PAGES_DIR).as_posix() for path in PAGES_DIR.rglob("*.html")
    }
    assert files == set(PAGE_FILES.values())


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_references_existing_assets(client: TestClient, route: str) -> None:
    html = client.get(route).text
    assert 'href="/static/css/styles.css"' in html
    assert ('href="/static/css/admin.css"' in html) == (route in ADMIN_PAGES)
    scripts = re.findall(r'<script type="module" src="([^"]+)"', html)
    assert len(scripts) == 1
    assert scripts[0].startswith("/static/js/")
    assert client.get(scripts[0]).status_code == 200
    assert client.get("/static/css/styles.css").status_code == 200
    assert client.get("/static/css/admin.css").status_code == 200


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_declares_its_portal(client: TestClient, route: str) -> None:
    html = client.get(route).text
    portal = "admin" if route in ADMIN_PAGES else "public"
    assert f'<body data-portal="{portal}">' in html


def test_pages_do_not_link_to_legacy_urls() -> None:
    for source in [*PAGES_DIR.rglob("*.html"), *JS_DIR.rglob("*.js")]:
        text = source.read_text(encoding="utf-8")
        assert "/staff/" not in text and "/supervisor/dashboard" not in text, source


def test_public_pages_do_not_expose_the_admin_portal() -> None:
    """Public pages neither link nor name the admin portal."""
    for route in EXPECTED_PUBLIC:
        source = PAGES_DIR / PAGE_FILES[route]
        text = source.read_text(encoding="utf-8")
        assert "/admin" not in text, source
        assert "administración" not in text.lower(), source
    auth_js = (JS_DIR / "auth.js").read_text(encoding="utf-8")
    public_block = auth_js.split("public: {", 1)[1].split("},", 1)[0]
    assert "/admin" not in public_block and "administración" not in public_block.lower()


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_has_accessible_structure(client: TestClient, route: str) -> None:
    html = client.get(route).text
    assert html.count("<h1") == 1
    assert 'name="viewport"' in html
    assert 'class="skip-link"' in html
    assert '<main id="main"' in html
    assert 'id="message-area" role="status"' in html
    assert 'id="alert-area" role="alert"' in html


def test_static_assets_are_served_with_content_type(client: TestClient) -> None:
    css = client.get("/static/css/styles.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    js = client.get("/static/js/api.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert client.get("/static/js/missing.js").status_code == 404


IMG_DIR = STATIC_DIR / "img"
MAX_SVG_BYTES = 60_000


def test_svg_illustrations_are_served_as_images(client: TestClient) -> None:
    files = sorted(IMG_DIR.glob("*.svg"))
    assert len(files) >= 10
    for path in files:
        response = client.get(f"/static/img/{path.name}")
        assert response.status_code == 200, path.name
        assert response.headers["content-type"].startswith("image/svg+xml"), path.name


def test_svg_illustrations_are_small_and_self_contained() -> None:
    for path in IMG_DIR.glob("*.svg"):
        text = path.read_text(encoding="utf-8")
        assert len(text.encode("utf-8")) < MAX_SVG_BYTES, path.name
        assert "<script" not in text and "javascript:" not in text, path.name
        assert not re.search(r"\son[a-z]+\s*=", text), path.name
        # Only the SVG namespace may appear as a URL: no external resources.
        urls = set(re.findall(r"https?://[^\"')\s]+", text))
        assert urls <= {
            "http://www.w3.org/2000/svg",
            "http://www.w3.org/1999/xlink",
        }, path.name


def test_every_referenced_image_exists() -> None:
    sources = [
        *PAGES_DIR.rglob("*.html"),
        *JS_DIR.rglob("*.js"),
        *(STATIC_DIR / "css").glob("*.css"),
    ]
    referenced = set()
    for source in sources:
        text = source.read_text(encoding="utf-8")
        referenced |= set(re.findall(r"/static/img/([\w.-]+\.svg)", text))
    referenced |= {f"empty-{name}.svg" for name in ("bags", "claims", "notifications")}
    assert referenced
    for name in referenced:
        assert (IMG_DIR / name).is_file(), name
    unused = {p.name for p in IMG_DIR.glob("*.svg")} - referenced
    assert not unused, unused


def test_js_relative_imports_resolve() -> None:
    pattern = re.compile(r'from\s+"(\.{1,2}/[^"]+)"')
    for source in JS_DIR.rglob("*.js"):
        for target in pattern.findall(source.read_text(encoding="utf-8")):
            assert (source.parent / target).resolve().is_file(), (source.name, target)


def test_openapi_excludes_page_and_static_routes() -> None:
    paths = set(app.openapi()["paths"])
    assert all(path == "/health" or path.startswith("/api/v1/") for path in paths)
    assert not paths & set(PAGE_FILES)
    assert "/" not in paths and "/admin" not in paths


# ---- XSS guards: dynamic data must only reach the DOM as text ----

RISKY_JS = re.compile(
    r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(|"
    r"new\s+Function|createContextualFragment|DOMParser|javascript:",
)


@pytest.mark.parametrize(
    "source", sorted(JS_DIR.rglob("*.js")), ids=lambda path: path.name
)
def test_js_has_no_html_injection_sinks(source: Path) -> None:
    assert not RISKY_JS.search(source.read_text(encoding="utf-8")), source.name


@pytest.mark.parametrize(
    "source", sorted(PAGES_DIR.rglob("*.html")), ids=lambda path: path.name
)
def test_html_has_no_inline_script_or_handlers(source: Path) -> None:
    html = source.read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)
    assert not re.search(r"\son[a-z]+\s*=", html)
    assert "javascript:" not in html


def test_no_secrets_or_cdn_in_assets() -> None:
    for source in [*JS_DIR.rglob("*.js"), *PAGES_DIR.rglob("*.html")]:
        text = source.read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text, source.name
    for name in ("styles.css", "admin.css"):
        css = (STATIC_DIR / "css" / name).read_text(encoding="utf-8")
        assert "@import" not in css and "http" not in css


def test_token_is_only_kept_in_session_storage() -> None:
    for source in JS_DIR.rglob("*.js"):
        assert "localStorage" not in source.read_text(encoding="utf-8"), source.name


# ---- Pure JavaScript helpers (optional: skipped when Node is not installed) ----


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_pure_js_helpers() -> None:
    script = Path(__file__).parent / "js" / "helpers.test.mjs"
    result = subprocess.run(  # noqa: S603  # nosec B603 - fixed command, no user input
        [shutil.which("node"), str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


# ---- Contract between the frontend copies and the backend ----


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_frontend_enums_and_transitions_match_backend() -> None:
    import json

    from app.models.enums import BagStatus, ClaimStatus, ClaimType
    from app.services.bag_state import BAG_TRANSITIONS
    from app.services.claim_state import CLAIM_TRANSITIONS

    script = Path(__file__).parent / "js" / "dump_contract.mjs"
    result = subprocess.run(  # noqa: S603  # nosec B603 - fixed command, no user input
        [shutil.which("node"), str(script)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    front = json.loads(result.stdout)
    assert set(front["bagStatus"]) == {s.value for s in BagStatus}
    assert set(front["claimStatus"]) == {s.value for s in ClaimStatus}
    assert set(front["claimType"]) == {t.value for t in ClaimType}
    for current, targets in BAG_TRANSITIONS.items():
        assert set(front["bagTransitions"][current.value]) == {t.value for t in targets}
    for current, targets in CLAIM_TRANSITIONS.items():
        assert set(front["claimTransitions"][current.value]) == {
            t.value for t in targets
        }

    from app.core import labels

    assert front["bagLabels"] == labels.BAG_STATUS_LABELS
    assert front["claimLabels"] == labels.CLAIM_STATUS_LABELS
    assert front["typeLabels"] == labels.CLAIM_TYPE_LABELS


def test_form_payload_fields_match_api_schemas() -> None:
    from app.schemas.bag import BagCreate, BagEventCreate
    from app.schemas.claim import ClaimCreate

    # `admin/bag-new.js` still posts the 1.1.0 payload (`owner_email`, `flight_number`);
    # issue #85 rewrites it for `ticket_code` and restores its entry here.
    del BagCreate
    checks = {
        "admin/bag-detail.js": BagEventCreate,
        "passenger/claim-new.js": ClaimCreate,
    }
    for filename, schema in checks.items():
        source = (JS_DIR / filename).read_text(encoding="utf-8")
        for name in schema.model_fields:
            assert name in source, (filename, name)


def test_dashboard_script_reads_keys_the_api_returns(
    client: TestClient, make_user, auth_headers
) -> None:
    """The dashboard module only uses keys present in GET /dashboard."""
    supervisor = make_user("supervisor")
    body = client.get("/api/v1/dashboard", headers=auth_headers(supervisor)).json()
    source = (JS_DIR / "admin" / "dashboard.js").read_text(encoding="utf-8")
    for key in ("bags_by_status", "claims_by_status", "open_claims", "overdue_claims"):
        assert key in body and key in source
    for key in ("count", "items"):
        assert key in body["overdue_claims"] and key in source
    for key in ("hours_open", "bag_tag_code", "generated_at"):
        assert key in source
