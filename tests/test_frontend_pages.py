"""Frontend shell: page routes, static assets, OpenAPI isolation and XSS guards."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers.pages import PAGE_FILES, PAGES_DIR, STATIC_DIR

JS_DIR = STATIC_DIR / "js"
EXPECTED_ROUTES = {
    "/login",
    "/register",
    "/notifications",
    "/passenger/bags",
    "/passenger/bags/view",
    "/passenger/claims/new",
    "/passenger/claims",
    "/passenger/claims/view",
    "/staff/bags",
    "/staff/bags/new",
    "/staff/bags/view",
    "/staff/claims",
    "/staff/claims/view",
    "/supervisor/dashboard",
}


def test_expected_routes_are_registered() -> None:
    assert EXPECTED_ROUTES <= set(PAGE_FILES)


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


def test_root_redirects_to_login(client: TestClient) -> None:
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"] == "/login"


def test_every_page_file_exists_and_is_routed() -> None:
    files = {
        path.relative_to(PAGES_DIR).as_posix() for path in PAGES_DIR.rglob("*.html")
    }
    assert files == set(PAGE_FILES.values())


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_references_existing_assets(client: TestClient, route: str) -> None:
    html = client.get(route).text
    assert 'href="/static/css/styles.css"' in html
    scripts = re.findall(r'<script type="module" src="([^"]+)"', html)
    assert len(scripts) == 1
    assert scripts[0].startswith("/static/js/")
    assert client.get(scripts[0]).status_code == 200
    assert client.get("/static/css/styles.css").status_code == 200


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


def test_js_relative_imports_resolve() -> None:
    pattern = re.compile(r'from\s+"(\.{1,2}/[^"]+)"')
    for source in JS_DIR.rglob("*.js"):
        for target in pattern.findall(source.read_text(encoding="utf-8")):
            assert (source.parent / target).resolve().is_file(), (source.name, target)


def test_openapi_excludes_page_and_static_routes() -> None:
    paths = set(app.openapi()["paths"])
    assert all(path == "/health" or path.startswith("/api/v1/") for path in paths)
    assert not paths & set(PAGE_FILES)
    assert "/" not in paths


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
    css = (STATIC_DIR / "css" / "styles.css").read_text(encoding="utf-8")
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

    checks = {
        "staff/bag-new.js": BagCreate,
        "staff/bag-detail.js": BagEventCreate,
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
    source = (JS_DIR / "supervisor" / "dashboard.js").read_text(encoding="utf-8")
    for key in ("bags_by_status", "claims_by_status", "open_claims", "overdue_claims"):
        assert key in body and key in source
    for key in ("count", "items"):
        assert key in body["overdue_claims"] and key in source
    for key in ("hours_open", "bag_tag_code", "generated_at"):
        assert key in source
