"""RF-07: claim list filters by status and type (BR-07)."""

import pytest
from fastapi.testclient import TestClient

URL = "/api/v1/claims"


@pytest.fixture
def claims(make_user, make_claim):
    ana = make_user("passenger")
    luis = make_user("passenger")
    return {
        "ana": ana,
        "luis": luis,
        "open_delayed": make_claim(ana, type_="retrasada", status="abierto"),
        "review_lost": make_claim(
            ana, bag_status="extraviado", type_="extraviada", status="en_revision"
        ),
        "done_damaged": make_claim(
            luis,
            bag_status="llegado",
            type_="danada",
            status="resuelto",
            resolution_note="Compensated.",
        ),
        "rejected_delayed": make_claim(
            luis, type_="retrasada", status="rechazado", resolution_note="No grounds."
        ),
    }


def _ids(response) -> set[int]:
    assert response.status_code == 200
    return {item["id"] for item in response.json()}


def test_filter_by_status(client: TestClient, make_user, auth_headers, claims) -> None:
    agent = make_user("agent")
    response = client.get(
        URL, params={"status": "en_revision"}, headers=auth_headers(agent)
    )
    assert _ids(response) == {claims["review_lost"].id}


def test_filter_by_type(client: TestClient, make_user, auth_headers, claims) -> None:
    agent = make_user("agent")
    response = client.get(
        URL, params={"type": "retrasada"}, headers=auth_headers(agent)
    )
    assert _ids(response) == {
        claims["open_delayed"].id,
        claims["rejected_delayed"].id,
    }


def test_filters_combine_with_and(
    client: TestClient, make_user, auth_headers, claims
) -> None:
    supervisor = make_user("supervisor")
    response = client.get(
        URL,
        params={"status": "rechazado", "type": "retrasada"},
        headers=auth_headers(supervisor),
    )
    assert _ids(response) == {claims["rejected_delayed"].id}


def test_combination_without_matches_returns_empty_list(
    client: TestClient, make_user, auth_headers, claims
) -> None:
    agent = make_user("agent")
    response = client.get(
        URL, params={"status": "abierto", "type": "danada"}, headers=auth_headers(agent)
    )
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("role", ["agent", "supervisor"])
def test_staff_without_filters_sees_all_claims(
    client: TestClient, make_user, auth_headers, claims, role: str
) -> None:
    staff = make_user(role)
    response = client.get(URL, headers=auth_headers(staff))
    assert len(_ids(response)) == 4


def test_passenger_filters_stay_within_own_claims(
    client: TestClient, auth_headers, claims
) -> None:
    response = client.get(
        URL, params={"type": "retrasada"}, headers=auth_headers(claims["ana"])
    )
    assert _ids(response) == {claims["open_delayed"].id}


@pytest.mark.parametrize(
    "params",
    [
        {"status": "cerrado"},
        {"type": "perdida"},
        {"status": "ABIERTO"},
        {"status": "abierto", "type": "x"},
    ],
)
def test_invalid_filter_values_return_422(
    client: TestClient, make_user, auth_headers, params: dict
) -> None:
    response = client.get(URL, params=params, headers=auth_headers(make_user("agent")))
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_filters_respect_pagination(
    client: TestClient, make_user, auth_headers, claims
) -> None:
    agent = make_user("agent")
    response = client.get(
        URL, params={"type": "retrasada", "limit": 1}, headers=auth_headers(agent)
    )
    assert len(response.json()) == 1
