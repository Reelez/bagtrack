"""B1: private pages and API responses are never cached; static and health are."""

import pytest
from fastapi.testclient import TestClient

from app.routers.pages import LEGACY_REDIRECTS, PAGE_FILES


@pytest.mark.parametrize("route", sorted(PAGE_FILES))
def test_page_shells_are_not_cacheable(client: TestClient, route: str) -> None:
    response = client.get(route)
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"


@pytest.mark.parametrize("route", sorted(LEGACY_REDIRECTS))
def test_legacy_redirects_are_not_cacheable(client: TestClient, route: str) -> None:
    response = client.get(route, follow_redirects=False)
    assert response.status_code == 308
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("route", ["/", "/admin", "/admin/login", "/admin/dashboard"])
def test_portal_entry_points_are_not_cacheable(client: TestClient, route: str) -> None:
    response = client.get(route, follow_redirects=False)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"


def test_api_success_is_not_cacheable(
    client: TestClient, make_user, auth_headers
) -> None:
    user = make_user("passenger")
    response = client.get("/api/v1/notifications", headers=auth_headers(user))
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"


def test_api_errors_are_not_cacheable(client: TestClient) -> None:
    response = client.get("/api/v1/notifications")
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"


def test_static_assets_are_not_forced_to_no_store(client: TestClient) -> None:
    response = client.get("/static/js/auth.js")
    assert response.status_code == 200
    assert "no-store" not in response.headers.get("cache-control", "")


def test_health_is_not_affected(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert "cache-control" not in response.headers
