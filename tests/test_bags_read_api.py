"""RF-04: passengers view their bags and history (BR-04, CA-04)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

BAGS = "/api/v1/bags"


@pytest.fixture
def world(make_user, make_bag):
    ana = make_user("passenger", email="ana@example.com")
    ben = make_user("passenger", email="ben@example.com")
    agent = make_user("agent")
    supervisor = make_user("supervisor")
    return {
        "ana": ana,
        "ben": ben,
        "agent": agent,
        "supervisor": supervisor,
        "ana_bag": make_bag(ana, tag_code="BT-000001"),
        "ana_bag2": make_bag(ana, status="en_transito", tag_code="BT-000002"),
        "ben_bag": make_bag(ben, status="retrasado", tag_code="BT-000003"),
    }


def test_passenger_lists_only_own_bags(client: TestClient, world, auth_headers) -> None:
    response = client.get(BAGS, headers=auth_headers(world["ana"]))
    assert response.status_code == 200
    tags = [bag["tag_code"] for bag in response.json()]
    assert tags == ["BT-000002", "BT-000001"]  # newest first
    assert all(bag["owner_id"] == world["ana"].id for bag in response.json())
    assert response.json()[0]["flight"]["number"]


def test_staff_sees_all_bags(client: TestClient, world, auth_headers) -> None:
    for role in ("agent", "supervisor"):
        response = client.get(BAGS, headers=auth_headers(world[role]))
        assert response.status_code == 200
        assert len(response.json()) == 3


def test_list_is_empty_for_passenger_without_bags(
    client: TestClient, make_user, auth_headers
) -> None:
    newcomer = make_user("passenger")
    response = client.get(BAGS, headers=auth_headers(newcomer))
    assert response.status_code == 200
    assert response.json() == []


def test_filters_by_status_and_tag_code_and_paginates(
    client: TestClient, world, auth_headers
) -> None:
    headers = auth_headers(world["agent"])
    by_status = client.get(BAGS, params={"status": "retrasado"}, headers=headers)
    assert [b["tag_code"] for b in by_status.json()] == ["BT-000003"]

    by_tag = client.get(BAGS, params={"tag_code": "BT-000001"}, headers=headers)
    assert [b["tag_code"] for b in by_tag.json()] == ["BT-000001"]

    page = client.get(BAGS, params={"limit": 1, "offset": 1}, headers=headers)
    assert [b["tag_code"] for b in page.json()] == ["BT-000002"]


def test_filters_never_leak_other_passengers_bags(
    client: TestClient, world, auth_headers
) -> None:
    response = client.get(
        BAGS, params={"tag_code": "BT-000003"}, headers=auth_headers(world["ana"])
    )
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"status": "volando"},
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
        {"limit": "abc"},
    ],
)
def test_invalid_query_params_return_422(
    client: TestClient, world, auth_headers, params: dict
) -> None:
    response = client.get(BAGS, params=params, headers=auth_headers(world["agent"]))
    assert response.status_code == 422


def test_owner_gets_bag_detail(client: TestClient, world, auth_headers) -> None:
    bag = world["ana_bag"]
    response = client.get(f"{BAGS}/{bag.id}", headers=auth_headers(world["ana"]))
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == bag.id
    assert body["status"] == "registrado"
    assert body["weight_kg"] is None
    assert body["flight"]["origin"] == "PTY"


def test_staff_gets_any_bag_detail(client: TestClient, world, auth_headers) -> None:
    bag = world["ben_bag"]
    for role in ("agent", "supervisor"):
        response = client.get(f"{BAGS}/{bag.id}", headers=auth_headers(world[role]))
        assert response.status_code == 200


def test_ca04_passenger_cannot_see_another_passengers_bag(
    client: TestClient, world, auth_headers
) -> None:
    other = world["ben_bag"]
    headers = auth_headers(world["ana"])
    foreign = client.get(f"{BAGS}/{other.id}", headers=headers)
    missing = client.get(f"{BAGS}/99999", headers=headers)
    assert foreign.status_code == 404
    assert missing.status_code == 404
    # Same body: the response does not reveal whether the bag exists.
    assert foreign.json() == missing.json()


def test_ca04_passenger_cannot_see_another_passengers_history(
    client: TestClient, world, auth_headers
) -> None:
    other = world["ben_bag"]
    headers = auth_headers(world["ana"])
    assert client.get(f"{BAGS}/{other.id}/events", headers=headers).status_code == 404
    assert client.get(f"{BAGS}/99999/events", headers=headers).status_code == 404


def test_history_is_chronological_and_owner_visible(
    client: TestClient, world, auth_headers
) -> None:
    bag = world["ana_bag"]
    agent_headers = auth_headers(world["agent"])
    for status, location in (
        ("en_transito", "PTY"),
        ("retrasado", "MIA"),
        ("llegado", "PTY"),
    ):
        response = client.post(
            f"{BAGS}/{bag.id}/events",
            json={"status": status, "location": location},
            headers=agent_headers,
        )
        assert response.status_code == 201

    response = client.get(f"{BAGS}/{bag.id}/events", headers=auth_headers(world["ana"]))
    assert response.status_code == 200
    events = response.json()
    assert [e["status"] for e in events] == ["en_transito", "retrasado", "llegado"]
    assert [e["id"] for e in events] == sorted(e["id"] for e in events)
    assert all(e["bag_id"] == bag.id for e in events)
    assert events[0]["created_by"] == world["agent"].id
    assert events[0]["created_at"].endswith("Z")


def test_staff_reads_history_and_empty_history_is_list(
    client: TestClient, world, auth_headers
) -> None:
    response = client.get(
        f"{BAGS}/{world['ben_bag'].id}/events", headers=auth_headers(world["agent"])
    )
    assert response.status_code == 200
    assert response.json() == []


def test_unauthenticated_requests_return_401(client: TestClient, world) -> None:
    bag_id = world["ana_bag"].id
    for url in (BAGS, f"{BAGS}/{bag_id}", f"{BAGS}/{bag_id}/events"):
        response = client.get(url)
        assert response.status_code == 401, url
        assert response.headers["www-authenticate"] == "Bearer"


def test_non_integer_bag_id_returns_422(
    client: TestClient, world, auth_headers
) -> None:
    response = client.get(f"{BAGS}/abc", headers=auth_headers(world["agent"]))
    assert response.status_code == 422


def test_service_filters_by_owner_for_passengers(db: Session, world) -> None:
    from app.services import bag_service

    own = bag_service.list_bags(db, world["ben"])
    assert [bag.tag_code for bag in own] == ["BT-000003"]
    assert len(bag_service.list_bags(db, world["supervisor"])) == 3
