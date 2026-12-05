"""RF-03: bag status changes (BR-02, BR-03, BR-09, BR-10; CA-03, CA-07 bag part)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Notification


def _url(bag_id: int) -> str:
    return f"/api/v1/bags/{bag_id}/events"


@pytest.fixture
def actors(make_user):
    return make_user("passenger"), make_user("agent"), make_user("supervisor")


def _body(status: str = "en_transito", **extra) -> dict:
    return {"status": status, "location": "PTY - Terminal 1", **extra}


def test_agent_changes_status_and_event_is_recorded(
    client: TestClient, db: Session, actors, make_bag, auth_headers
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger)
    response = client.post(
        _url(bag.id), json=_body(note="Loaded"), headers=auth_headers(agent)
    )
    assert response.status_code == 201
    body = response.json()
    assert body["bag_id"] == bag.id
    assert body["status"] == "en_transito"
    assert body["location"] == "PTY - Terminal 1"
    assert body["note"] == "Loaded"
    assert body["created_by"] == agent.id
    db.refresh(bag)
    assert bag.status == "en_transito"
    assert db.query(BagEvent).filter_by(bag_id=bag.id).count() == 1


def test_supervisor_can_change_status(
    client: TestClient, actors, make_bag, auth_headers
) -> None:
    passenger, _, supervisor = actors
    bag = make_bag(passenger)
    response = client.post(_url(bag.id), json=_body(), headers=auth_headers(supervisor))
    assert response.status_code == 201
    assert response.json()["note"] is None


def test_full_happy_path_to_entregado(
    client: TestClient, db: Session, actors, make_bag, auth_headers
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger)
    headers = auth_headers(agent)
    for status in ("en_transito", "retrasado", "extraviado", "llegado", "entregado"):
        response = client.post(_url(bag.id), json=_body(status), headers=headers)
        assert response.status_code == 201, status
    db.refresh(bag)
    assert bag.status == "entregado"
    assert db.query(BagEvent).filter_by(bag_id=bag.id).count() == 5


def test_ca03_transition_out_of_entregado_returns_409(
    client: TestClient, db: Session, actors, make_bag, auth_headers
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger, status="entregado")
    response = client.post(
        _url(bag.id), json=_body("en_transito"), headers=auth_headers(agent)
    )
    assert response.status_code == 409
    db.refresh(bag)
    assert bag.status == "entregado"
    assert db.query(BagEvent).count() == 0
    assert db.query(Notification).count() == 0


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("registrado", "llegado"),
        ("registrado", "registrado"),
        ("en_transito", "en_transito"),
        ("en_transito", "entregado"),
        ("retrasado", "en_transito"),
        ("llegado", "retrasado"),
        ("extraviado", "entregado"),
    ],
)
def test_invalid_transitions_return_409(
    client: TestClient, actors, make_bag, auth_headers, current: str, target: str
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger, status=current)
    response = client.post(
        _url(bag.id), json=_body(target), headers=auth_headers(agent)
    )
    assert response.status_code == 409
    assert "detail" in response.json()


def test_ca07_exactly_one_notification_per_change(
    client: TestClient, db: Session, actors, make_bag, auth_headers
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger)
    headers = auth_headers(agent)
    client.post(_url(bag.id), json=_body("en_transito"), headers=headers)
    assert db.query(Notification).count() == 1
    client.post(_url(bag.id), json=_body("retrasado", location="MIA"), headers=headers)
    assert db.query(Notification).count() == 2

    notes = db.query(Notification).order_by(Notification.id).all()
    assert all(n.user_id == passenger.id for n in notes)
    assert all(n.related_bag_id == bag.id and n.related_claim_id is None for n in notes)
    assert bag.tag_code in notes[1].subject
    assert "retrasado" in notes[1].body and "MIA" in notes[1].body


def test_rejected_change_creates_no_notification(
    client: TestClient, db: Session, actors, make_bag, auth_headers
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger)
    client.post(_url(bag.id), json=_body("llegado"), headers=auth_headers(agent))
    assert db.query(Notification).count() == 0


def test_br10_passenger_cannot_change_status(
    client: TestClient, db: Session, actors, make_bag, auth_headers
) -> None:
    passenger, *_ = actors
    bag = make_bag(passenger)
    response = client.post(_url(bag.id), json=_body(), headers=auth_headers(passenger))
    assert response.status_code == 403
    db.refresh(bag)
    assert bag.status == "registrado"


def test_unauthenticated_returns_401(client: TestClient, actors, make_bag) -> None:
    passenger, *_ = actors
    bag = make_bag(passenger)
    assert client.post(_url(bag.id), json=_body()).status_code == 401


def test_unknown_bag_returns_404(client: TestClient, actors, auth_headers) -> None:
    _, agent, _ = actors
    response = client.post(_url(9999), json=_body(), headers=auth_headers(agent))
    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "volando", "location": "X"},
        {"status": "en_transito"},
        {"status": "en_transito", "location": ""},
        {"status": "en_transito", "location": "   "},
        {"status": "en_transito", "location": "x" * 121},
        {"status": "en_transito", "location": "X", "note": "n" * 501},
        {"location": "X"},
    ],
)
def test_invalid_payload_returns_422(
    client: TestClient, actors, make_bag, auth_headers, payload: dict
) -> None:
    passenger, agent, _ = actors
    bag = make_bag(passenger)
    response = client.post(_url(bag.id), json=payload, headers=auth_headers(agent))
    assert response.status_code == 422


def test_registered_bag_then_status_change_end_to_end(
    client: TestClient, db: Session, make_user, make_flight, auth_headers
) -> None:
    agent = make_user("agent")
    make_user("passenger", email="ana@example.com")
    make_flight("CM123")
    headers = auth_headers(agent)
    created = client.post(
        "/api/v1/bags",
        json={
            "tag_code": "BT-111111",
            "owner_email": "ana@example.com",
            "flight_number": "CM123",
            "description": "Blue bag",
        },
        headers=headers,
    )
    bag_id = created.json()["id"]
    response = client.post(_url(bag_id), json=_body(), headers=headers)
    assert response.status_code == 201
    assert db.get(Bag, bag_id).status == "en_transito"
    assert db.query(BagEvent).filter_by(bag_id=bag_id).count() == 2
    assert db.query(Notification).count() == 1
