"""RF-04: staff read bags and history (BR-04, CA-04 at service level)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

BAGS = "/api/v1/bags"


@pytest.fixture
def world(make_user, make_ticket, make_bag):
    ana = make_ticket("AAAAAA", passenger_name="Ana Perez")
    ben = make_ticket("BBBBBB", passenger_name="Ben Diaz")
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


def test_staff_lists_every_bag_newest_first(
    client: TestClient, world, auth_headers
) -> None:
    for role in ("agent", "supervisor"):
        response = client.get(BAGS, headers=auth_headers(world[role]))
        assert response.status_code == 200
        assert [b["tag_code"] for b in response.json()] == [
            "BT-000003",
            "BT-000002",
            "BT-000001",
        ]


def test_bag_out_exposes_ticket_and_passenger_not_internal_ids(
    client: TestClient, world, auth_headers
) -> None:
    body = client.get(BAGS, headers=auth_headers(world["agent"])).json()[-1]
    assert body["ticket_code"] == "AAAAAA"
    assert body["passenger_name"] == "Ana Perez"
    assert body["flight"]["number"]
    assert "owner_id" not in body and "ticket_id" not in body


def test_list_is_empty_without_bags(
    client: TestClient, make_user, auth_headers
) -> None:
    response = client.get(BAGS, headers=auth_headers(make_user("agent")))
    assert response.status_code == 200
    assert response.json() == []


def test_filters_by_status_tag_code_and_ticket_code_and_paginates(
    client: TestClient, world, auth_headers
) -> None:
    headers = auth_headers(world["agent"])
    by_status = client.get(BAGS, params={"status": "retrasado"}, headers=headers)
    assert [b["tag_code"] for b in by_status.json()] == ["BT-000003"]

    by_tag = client.get(BAGS, params={"tag_code": "BT-000001"}, headers=headers)
    assert [b["tag_code"] for b in by_tag.json()] == ["BT-000001"]

    by_ticket = client.get(BAGS, params={"ticket_code": "AAAAAA"}, headers=headers)
    assert [b["tag_code"] for b in by_ticket.json()] == ["BT-000002", "BT-000001"]

    page = client.get(BAGS, params={"limit": 1, "offset": 1}, headers=headers)
    assert [b["tag_code"] for b in page.json()] == ["BT-000002"]


def test_ticket_code_filter_is_normalized_and_combines_with_other_filters(
    client: TestClient, world, auth_headers
) -> None:
    headers = auth_headers(world["agent"])
    response = client.get(
        BAGS,
        params={"ticket_code": "a-aa aaa", "status": "en_transito"},
        headers=headers,
    )
    assert [b["tag_code"] for b in response.json()] == ["BT-000002"]
    unknown = client.get(BAGS, params={"ticket_code": "ZZZZZZ"}, headers=headers)
    assert unknown.status_code == 200
    assert unknown.json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"status": "volando"},
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
        {"limit": "abc"},
        {"ticket_code": "ABC"},
        {"ticket_code": "AAAAA0"},
    ],
)
def test_invalid_query_params_return_422(
    client: TestClient, world, auth_headers, params: dict
) -> None:
    response = client.get(BAGS, params=params, headers=auth_headers(world["agent"]))
    assert response.status_code == 422


def test_staff_gets_any_bag_detail(client: TestClient, world, auth_headers) -> None:
    bag = world["ben_bag"]
    for role in ("agent", "supervisor"):
        response = client.get(f"{BAGS}/{bag.id}", headers=auth_headers(world[role]))
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == bag.id
        assert body["status"] == "retrasado"
        assert body["weight_kg"] is None
        assert body["flight"]["origin"] == "PTY"
        assert body["ticket_code"] == "BBBBBB"


def test_missing_bag_returns_404(client: TestClient, world, auth_headers) -> None:
    headers = auth_headers(world["agent"])
    assert client.get(f"{BAGS}/99999", headers=headers).status_code == 404
    assert client.get(f"{BAGS}/99999/events", headers=headers).status_code == 404


def test_ca04_ticket_cannot_see_another_tickets_bag(db: Session, world) -> None:
    """BR-04 at service level: a foreign bag is as missing as a nonexistent one."""
    import pytest as _pytest

    from app.core.exceptions import NotFoundError
    from app.services import bag_service

    own = bag_service.get_ticket_bag(db, world["ana"].id, world["ana_bag"].id)
    assert own.id == world["ana_bag"].id
    with _pytest.raises(NotFoundError) as foreign:
        bag_service.get_ticket_bag(db, world["ana"].id, world["ben_bag"].id)
    with _pytest.raises(NotFoundError) as missing:
        bag_service.get_ticket_bag(db, world["ana"].id, 99999)
    assert foreign.value.message == missing.value.message


def test_history_is_chronological(client: TestClient, world, auth_headers) -> None:
    bag = world["ana_bag"]
    headers = auth_headers(world["agent"])
    for status, location in (
        ("en_transito", "PTY"),
        ("retrasado", "MIA"),
        ("llegado", "PTY"),
    ):
        response = client.post(
            f"{BAGS}/{bag.id}/events",
            json={"status": status, "location": location},
            headers=headers,
        )
        assert response.status_code == 201

    response = client.get(f"{BAGS}/{bag.id}/events", headers=headers)
    assert response.status_code == 200
    events = response.json()
    assert [e["status"] for e in events] == ["en_transito", "retrasado", "llegado"]
    assert [e["id"] for e in events] == sorted(e["id"] for e in events)
    assert all(e["bag_id"] == bag.id for e in events)
    assert events[0]["created_by"] == world["agent"].id
    assert events[0]["created_at"].endswith("Z")


def test_empty_history_is_a_list(client: TestClient, world, auth_headers) -> None:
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
