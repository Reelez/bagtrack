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
    REMOVED_PAGE_REDIRECTS,
    STATIC_DIR,
)

JS_DIR = STATIC_DIR / "js"
EXPECTED_PUBLIC = {
    "/",
    "/lost-bag",
    "/track",
    "/track/bag",
    "/track/claims/new",
    "/track/claims",
    "/track/claims/view",
}
EXPECTED_ADMIN = {
    "/admin",
    "/admin/login",
    "/admin/dashboard",
    "/admin/bags",
    "/admin/bags/view",
    "/admin/claims",
    "/admin/claims/view",
    "/admin/notifications",
}
EXPECTED_REDIRECTS = {
    "/staff/bags": "/admin/bags",
    "/staff/bags/view": "/admin/bags/view",
    "/staff/claims": "/admin/claims",
    "/staff/claims/view": "/admin/claims/view",
    "/supervisor/dashboard": "/admin/dashboard",
}
# Pages of the account-based portal removed by ADR-0009 (issue #85).
EXPECTED_REMOVED = {
    "/login",
    "/register",
    "/notifications",
    "/passenger/bags",
    "/passenger/bags/view",
    "/passenger/claims",
    "/passenger/claims/new",
    "/passenger/claims/view",
}
TRACK_PAGES = sorted(route for route in EXPECTED_PUBLIC if route.startswith("/track"))


def test_expected_routes_are_registered() -> None:
    assert set(PUBLIC_PAGES) == EXPECTED_PUBLIC
    assert set(ADMIN_PAGES) == EXPECTED_ADMIN
    assert set(PAGE_FILES) == EXPECTED_PUBLIC | EXPECTED_ADMIN
    assert LEGACY_REDIRECTS == EXPECTED_REDIRECTS
    assert set(REMOVED_PAGE_REDIRECTS) == EXPECTED_REMOVED
    assert set(REMOVED_PAGE_REDIRECTS.values()) == {"/"}
    assert not set(PAGE_FILES) & set(LEGACY_REDIRECTS)
    assert not set(PAGE_FILES) & set(REMOVED_PAGE_REDIRECTS)
    assert not set(LEGACY_REDIRECTS) & set(REMOVED_PAGE_REDIRECTS)


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_route_returns_html(client: TestClient, route: str) -> None:
    response = client.get(route)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<html lang="es">' in response.text


def test_pages_do_not_need_a_query_string(client: TestClient) -> None:
    # Detail pages read ?id= in the browser; the shell itself is always the same.
    assert client.get("/track/bag?id=1").status_code == 200
    assert client.get("/track/claims/new?bag_id=1").status_code == 200
    assert client.get("/track/claims/view?id=1").status_code == 200


def test_root_is_the_public_landing_with_the_lookup_form(client: TestClient) -> None:
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 200
    html = response.text
    assert 'data-portal="public"' in html
    # The only entry of the public portal is the lookup form: no login, no sign up.
    for fragment in (
        'href="/login"',
        'href="/register"',
        "Iniciar sesión",
        "Crear cuenta",
    ):
        assert fragment not in html, fragment
    for element_id in (
        "lookup-form",
        "ticket-code",
        "cedula",
        "lookup-submit",
        "lockout-timer",
    ):
        assert f'id="{element_id}"' in html, element_id
    assert 'name="ticket_code"' in html and 'name="cedula"' in html
    # Three step cues below the form.
    assert "Ingresa tus datos" in html
    assert "Mira dónde va tu equipaje" in html
    assert "Reclama si hace falta" in html


def test_lookup_form_is_safe_without_javascript(client: TestClient) -> None:
    """If the script does not run, the browser must not put the ID in the URL."""
    html = client.get("/").text
    form = re.search(r'<form id="lookup-form"[^>]*>', html)
    assert form is not None
    assert 'method="post"' in form.group(0)
    assert client.post("/", data={"cedula": "x"}).status_code == 405


def test_lookup_fields_are_labelled_and_forgiving(client: TestClient) -> None:
    html = client.get("/").text
    for field in ("ticket-code", "cedula"):
        assert f'<label for="{field}">' in html
        tag = re.search(rf'<input id="{field}"[^>]*>', html)
        assert tag is not None
        assert 'autocomplete="off"' in tag.group(0)
        assert 'spellcheck="false"' in tag.group(0)
        assert "required" in tag.group(0)
        assert f'aria-describedby="{field}-hint"' in tag.group(0)
        assert f'id="{field}-hint"' in html
    assert 'autocapitalize="characters"' in html
    assert "Q4K7MZ" in html and "PA1234567" in html
    assert "con o sin guiones o espacios" in html


def test_lookup_form_uses_the_purchase_id_and_passport_copy(client: TestClient) -> None:
    html = client.get("/").text
    assert "ID de compra *</label>" in html
    assert "Número de pasaporte *</label>" in html
    assert "Escribe tu ID de compra y tu número de pasaporte." in html
    assert "Escríbelo como prefieras: con o sin guiones o espacios." in html
    assert "Cédula" not in html
    # Fields and button sit inside one framed panel, with a divider before the button.
    panel = html.index('class="form-panel"')
    assert panel < html.index('id="ticket-code"') < html.index('id="cedula"')
    assert html.index('id="cedula"') < html.index('class="form-actions"')
    assert html.index('class="form-actions"') < html.index('id="lookup-submit"')


def test_static_assets_are_revalidated_on_every_load(client: TestClient) -> None:
    for path in ("/static/css/styles.css", "/static/js/home.js"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"
        assert response.headers.get("etag")


def test_landing_hero_is_a_wordmark_with_the_form_beside_it(client: TestClient) -> None:
    html = client.get("/").text
    assert 'class="landing"' in html and 'class="landing-hero"' in html
    h1 = '<h1 id="page-title" class="wordmark">'
    assert h1 + 'BAG<span class="wordmark-accent">TRACK</span></h1>' in html
    assert html.count("<h1") == 1
    assert "¿Dónde está mi" not in html and "maleta</span>" not in html
    # Wordmark column first, then the lookup card, both inside the hero.
    hero = html.index('class="landing-hero"')
    assert hero < html.index('class="hero-body"') < html.index('class="mini-form"')
    assert html.index('class="mini-form"') < html.index('class="landing-body"')
    # Animated scene reused as a background; no other luggage image above the fold.
    assert "/static/img/hero-scene.svg" in html and "/static/img/hero-plane.svg" in html
    assert html.index("/static/img/icon-bag.svg") > html.index('class="landing-body"')
    assert 'class="label-hint"' in html and "6 caracteres" in html
    assert "http://" not in html and "https://" not in html
    assert 'class="hero-tag"' in html and "BT-123456" in html
    assert "Equipaje</span>" in html and "Sin cuenta ni contraseña" not in html
    assert "Consulta el estado y la ruta" in html
    assert "/admin" not in html


def test_landing_css_has_no_external_requests_and_honors_reduced_motion(
    client: TestClient,
) -> None:
    css = client.get("/static/css/styles.css").text
    assert ".landing-hero {" in css and ".wordmark {" in css
    assert "http" not in css
    assert "https://" not in css and "@import" not in css
    assert "prefers-reduced-motion: reduce" in css
    # Cream luggage tag restyled (hidden under lg) and flat 10px inputs on the card.
    assert "#fbf6e6" in css and "#1e293b" in css and "min-width: 64rem" in css
    assert "#f8fafc" in css and "#cbd5e1" in css and "border-radius: 10px" in css
    assert "linear-gradient(90deg, rgba(11, 19, 43" in css


def test_landing_neumorphism_is_scoped_to_the_landing_and_accessible(
    client: TestClient,
) -> None:
    css = client.get("/static/css/styles.css").text
    start = css.index("Landing: neumorphism trial")
    nm = css[start:]
    # Tokens live on body.landing and every rule of the trial is landing-scoped.
    assert "body.landing {" in nm and "--nm-base: #e6ebf2" in nm
    assert "--nm-light: #ffffff" in nm and "--nm-dark: #b8c2d3" in nm
    rules = re.findall(r"^([^\s@/}][^{]*)\{", nm, flags=re.MULTILINE)
    assert rules and all(sel.strip().startswith("body.landing") for sel in rules[1:]), [
        s for s in rules if not s.strip().startswith("body.landing")
    ]
    # Raised and inset shadows.
    assert "--nm-raised:" in nm and "--nm-inset:" in nm and "inset 5px 5px 10px" in nm
    # Dark ink, visible input edge, strong blue focus ring, solid accent button.
    assert "--nm-ink: #1e293b" in nm and "--nm-ink-help: #475569" in nm
    assert "border: 1.5px solid var(--nm-edge)" in nm
    assert "outline: 3px solid var(--nm-accent)" in nm
    assert "--nm-accent: #1d4ed8" in nm and "background: var(--nm-accent);" in nm
    assert "body.landing .button:focus-visible" in nm
    # Reduced motion honoured inside the trial; no external requests.
    assert "prefers-reduced-motion: reduce" in nm
    assert "http" not in nm and "@import" not in nm and "url(" not in nm
    # Full-screen, responsive hero: fills the viewport edge to edge, no sideways scroll.
    assert "min-height: calc(100svh - var(--nm-header-h))" in nm
    assert "overflow-x: clip" in nm and "border-radius: 0;" in nm
    assert "min-width: 62rem" in nm and "max-width: 40rem" in nm and "cqw" in nm


def test_lookup_form_text_is_large_and_framed(client: TestClient) -> None:
    css = client.get("/static/css/styles.css").text
    assert ".form-panel {" in css and ".form-actions {" in css
    assert "min-height: 3.75rem" in css and "font-size: 1.3125rem" in css


def test_lookup_card_has_icons_preview_and_trust_note(client: TestClient) -> None:
    html = client.get("/").text
    assert 'class="mini-form"' in html and "Consulta tu equipaje" in html
    assert "Tarda menos de un minuto." in html
    assert html.count('class="input-icon"') == 2
    assert 'id="ticket-code-preview"' in html
    assert 'class="privacy-note"' in html and "no se guarda en tu navegador" in html
    assert "<svg" in html and "<script>" not in html and "style=" not in html


@pytest.mark.parametrize("route", TRACK_PAGES)
def test_track_pages_have_a_stable_shell(client: TestClient, route: str) -> None:
    html = client.get(route).text
    assert '<header id="site-header" class="site-header"></header>' in html
    assert 'id="view"' in html
    # The shell never carries lookup data: the header is drawn by the script.
    assert "Terminar consulta" not in html


@pytest.mark.parametrize("old", sorted(EXPECTED_REMOVED))
def test_removed_pages_redirect_to_the_landing_page(
    client: TestClient, old: str
) -> None:
    response = client.get(old, follow_redirects=False)
    assert response.status_code == 308
    assert response.headers["location"] == "/"
    assert response.headers["cache-control"] == "no-store"


def test_removed_pages_drop_the_query_string(client: TestClient) -> None:
    # The old identifiers mean nothing without a lookup; nothing is carried over.
    for old in (
        "/passenger/bags/view?id=7",
        "/passenger/claims/new?bag_id=3",
        "/login?x=1",
    ):
        response = client.get(old, follow_redirects=False)
        assert response.status_code == 308
        assert response.headers["location"] == "/"
    followed = client.get("/passenger/claims/view?id=3")
    assert followed.status_code == 200
    assert 'id="lookup-form"' in followed.text


def test_removed_pages_have_no_files_or_modules() -> None:
    for name in ("login", "register", "notifications"):
        assert not (PAGES_DIR / f"{name}.html").exists()
    assert not (PAGES_DIR / "passenger").exists()
    assert not (JS_DIR / "passenger").exists()
    for name in ("login", "register", "notifications"):
        assert not (JS_DIR / f"{name}.js").exists()
    assert (JS_DIR / "admin" / "login.js").is_file()
    assert (JS_DIR / "admin" / "notifications.js").is_file()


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
    paths = set(app.openapi()["paths"])
    assert not paths & set(LEGACY_REDIRECTS)
    assert not paths & set(REMOVED_PAGE_REDIRECTS)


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
    assert f'<body data-portal="{portal}"' in html


def test_pages_do_not_link_to_legacy_urls() -> None:
    for source in [*PAGES_DIR.rglob("*.html"), *JS_DIR.rglob("*.js")]:
        text = source.read_text(encoding="utf-8")
        assert "/staff/" not in text and "/supervisor/dashboard" not in text, source


PUBLIC_MODULES = [
    JS_DIR / "home.js",
    JS_DIR / "normalize.js",
    JS_DIR / "messages.js",
    JS_DIR / "lost-bag.js",
    JS_DIR / "lost-bag-rules.js",
    *sorted((JS_DIR / "track").glob("*.js")),
]


def test_public_pages_do_not_expose_the_admin_portal() -> None:
    """Public pages and their modules neither link nor name the admin portal."""
    for route in EXPECTED_PUBLIC:
        source = PAGES_DIR / PAGE_FILES[route]
        text = source.read_text(encoding="utf-8")
        assert "/admin" not in text, source
        assert "administración" not in text.lower(), source
    assert len(PUBLIC_MODULES) >= 8
    for source in PUBLIC_MODULES:
        text = source.read_text(encoding="utf-8")
        assert "/admin" not in text, source
        assert "administración" not in text.lower(), source


def test_public_pages_have_no_login_or_register_links() -> None:
    for source in [*PAGES_DIR.glob("*.html"), *(PAGES_DIR / "track").glob("*.html")]:
        text = source.read_text(encoding="utf-8")
        assert 'href="/login"' not in text and 'href="/register"' not in text, source
        assert "/passenger" not in text, source
    for source in [*PUBLIC_MODULES, JS_DIR / "layout.js", JS_DIR / "auth.js"]:
        text = source.read_text(encoding="utf-8")
        assert "/passenger" not in text and '"/register"' not in text, source
        assert '"/login"' not in text and '"/notifications"' not in text, source


def test_public_modules_never_put_lookup_data_in_the_url() -> None:
    home = (JS_DIR / "home.js").read_text(encoding="utf-8")
    # The ID is only read from its input and sent in the request body.
    assert "cedula" in home
    for forbidden in (
        "location.search",
        "searchParams",
        "?cedula",
        "&cedula",
        "?ticket",
    ):
        assert forbidden not in home, forbidden
    assert 'apiPost("/tracking/lookup", verdict.payload, { auth: false })' in home
    for source in PUBLIC_MODULES:
        text = source.read_text(encoding="utf-8")
        assert "localStorage" not in text and "document.cookie" not in text, source
        # Nothing stores the ID document; only auth.js touches the lookup keys.
        assert "setItem" not in text or source.name == "ui.js", source


def test_only_the_lookup_token_and_summary_are_stored() -> None:
    auth_js = (JS_DIR / "auth.js").read_text(encoding="utf-8")
    assert 'const TICKET_TOKEN_KEY = "bagtrack_ticket_token";' in auth_js
    assert 'const TICKET_KEY = "bagtrack_ticket";' in auth_js
    assert "cedula" not in auth_js.lower()
    stored = re.findall(r"sessionStorage\.setItem\((\w+)", auth_js)
    assert sorted(stored) == ["TICKET_KEY", "TICKET_TOKEN_KEY", "TOKEN_KEY", "USER_KEY"]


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


# ---- Lost-bag flow (ADR-0010, issue #99) ----


def test_landing_has_a_visible_lost_bag_button(client: TestClient) -> None:
    html = client.get("/").text
    link = re.search(r'<a href="/lost-bag"[^>]*>([^<]*)</a>', html)
    assert link is not None
    assert link.group(1) == "Perdí mi maleta"
    assert 'class="button button-secondary"' in link.group(0)
    # In the hero, before the lookup card: visible without scrolling.
    assert html.index("/lost-bag") < html.index('class="mini-form"')
    assert html.count('href="/lost-bag"') == 1
    assert html.count("<h1") == 1


def test_lost_bag_page_is_public_and_has_the_three_fields(client: TestClient) -> None:
    response = client.get("/lost-bag")
    assert response.status_code == 200
    html = response.text
    assert "Perdí mi maleta" in html
    for field, kind in (
        ("flight-number", "text"),
        ("passport", "text"),
        ("flight-date", "date"),
    ):
        assert f'<label for="{field}">' in html
        tag = re.search(rf'<input id="{field}"[^>]*>', html)
        assert tag is not None
        assert f'type="{kind}"' in tag.group(0)
        assert "required" in tag.group(0)
        assert f'aria-describedby="{field}-hint"' in tag.group(0)
        assert f'id="{field}-hint"' in html
    assert 'name="flight_number"' in html and 'name="cedula"' in html
    assert 'name="flight_date"' in html
    assert "Número de vuelo *</label>" in html
    assert "Número de pasaporte *</label>" in html
    assert "Fecha del vuelo *</label>" in html
    assert 'id="lockout-timer"' in html
    assert "/admin" not in html and "ID de compra *" not in html
    # The results container is filled by the script and hidden until then.
    assert 'id="results"' in html and 'src="/static/js/lost-bag.js"' in html


def test_lost_bag_form_is_safe_without_javascript(client: TestClient) -> None:
    """If the script does not run, the browser must not put the passport in the URL."""
    form = re.search(r'<form id="lost-form"[^>]*>', client.get("/lost-bag").text)
    assert form is not None
    assert 'method="post"' in form.group(0)
    assert client.post("/lost-bag", data={"cedula": "x"}).status_code == 405


def test_lost_bag_modules_never_put_data_in_the_url() -> None:
    page = (JS_DIR / "lost-bag.js").read_text(encoding="utf-8")
    rules = (JS_DIR / "lost-bag-rules.js").read_text(encoding="utf-8")
    assert (
        'apiPost("/tracking/lookup-by-flight", verdict.payload, { auth: false })'
        in page
    )
    for source in (page, rules):
        for forbidden in (
            "location.search",
            "searchParams",
            "?cedula",
            "&cedula",
            "?flight",
            "&flight",
            "localStorage",
            "document.cookie",
        ):
            assert forbidden not in source, forbidden
        assert "setItem" not in source
    # The only query string built carries a bag id, a claim type and the origin.
    queries = re.findall(r"\?[a-z_]+=[^`\"]*", rules)
    assert queries
    assert all(
        "cedula" not in q and "flight" not in q and "passport" not in q for q in queries
    )
    # The passport is cleared from its input once the request is sent.
    assert 'passportInput.value = ""' in page


def test_lost_bag_page_offers_the_existing_claim_flow() -> None:
    page = (JS_DIR / "lost-bag.js").read_text(encoding="utf-8")
    assert "Crear reclamo" in page and "Ver mi reclamo" in page
    assert "Terminar consulta" in page and "endLookup" in page
    assert "Retrasada" in (JS_DIR / "labels.js").read_text(encoding="utf-8")
    claim_new = (JS_DIR / "track" / "claim-new.js").read_text(encoding="utf-8")
    assert "parseClaimPreselect" in claim_new and "claimViewPath" in claim_new
    # The ticket session keys are the ones of the purchase ID lookup.
    assert "saveTicketSession(data)" in page


def test_every_lost_bag_asset_is_served(client: TestClient) -> None:
    for path in ("/static/js/lost-bag.js", "/static/js/lost-bag-rules.js"):
        response = client.get(path)
        assert response.status_code == 200
        assert "javascript" in response.headers["content-type"]


# ---- Pure JavaScript helpers (optional: skipped when Node is not installed) ----


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
@pytest.mark.parametrize(
    "name",
    ["helpers.test.mjs", "lookup.test.mjs", "lost-bag.test.mjs"],
)
def test_pure_js_helpers(name: str) -> None:
    script = Path(__file__).parent / "js" / name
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

    # The admin register-bag screen was removed (issue #105); POST /bags stays API-only.
    del BagCreate
    checks = {
        "admin/bag-detail.js": BagEventCreate,
        "track/claim-new.js": ClaimCreate,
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


def test_claim_flow_exposes_a_per_bag_action_and_a_confirmation_screen() -> None:
    track = JS_DIR / "track"
    action = (track / "claim-action.js").read_text(encoding="utf-8")
    assert "aria-disabled" in action and "aria-describedby" in action
    for module in ("summary.js", "bag.js"):
        source = (track / module).read_text(encoding="utf-8")
        assert "renderClaimAction" in source, module
    form = (track / "claim-new.js").read_text(encoding="utf-8")
    assert "showConfirmation" in form and "Número de reclamo" in form
    assert "Enviando reclamo..." in form
    summary = (track / "summary.js").read_text(encoding="utf-8")
    assert "/tracking/claims" in summary


def test_admin_nav_links_to_the_architecture_diagram(client: TestClient) -> None:
    layout = (JS_DIR / "layout.js").read_text(encoding="utf-8")
    assert "/static/diagrams/architecture.html" in layout
    assert '"_blank"' in layout and '"noopener"' in layout
    response = client.get("/static/diagrams/architecture.html")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "BagTrack" in response.text


def test_cache_headers_split_private_pages_static_assets_and_missing_files(
    client: TestClient,
) -> None:
    assert client.get("/admin/login").headers["cache-control"] == "no-store"
    assert client.get("/api/v1/auth/me").headers["cache-control"] == "no-store"
    diagram = client.get("/static/diagrams/architecture.html")
    assert diagram.headers["cache-control"] == "no-cache"
    missing = client.get("/static/does-not-exist.js")
    assert missing.status_code == 404
    assert "no-store" not in missing.headers.get("cache-control", "")


def test_admin_detail_pages_show_the_passenger_identity_not_internal_ids() -> None:
    claim = (JS_DIR / "admin" / "claim-detail.js").read_text(encoding="utf-8")
    bag = (JS_DIR / "admin" / "bag-detail.js").read_text(encoding="utf-8")
    assert "claimant_id" not in claim
    assert "owner_id" not in bag
    for source, name in ((claim, "claim"), (bag, "bag")):
        assert "Pasajero (id)" not in source and "Dueño (id)" not in source
        assert f"{name}.passenger_name" in source
        assert f"{name}.ticket_code" in source
        assert f"{name}.passenger_document" in source
        assert '"Código de compra"' in source
        assert '"Pasaporte"' in source


@pytest.mark.parametrize("route", ["/admin/bags/new", "/staff/bags/new"])
def test_register_bag_pages_are_removed(client: TestClient, route: str) -> None:
    assert client.get(route, follow_redirects=False).status_code == 404


def test_nothing_links_to_the_removed_register_bag_screen() -> None:
    assert not (STATIC_DIR / "pages" / "admin" / "bag-new.html").exists()
    assert not (JS_DIR / "admin" / "bag-new.js").exists()
    for path in STATIC_DIR.rglob("*"):
        if path.suffix in {".html", ".js"}:
            text = path.read_text(encoding="utf-8")
            assert "bags/new" not in text, path
            assert "Registrar maleta" not in text, path
