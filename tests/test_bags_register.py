"""RF-02: bag registration by ticket code (BR-01, BR-02, BR-10; CA-08; CA-09)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Notification

URL = "/api/v1/bags"


@pytest.fixture
def setup(db: Session, make_user, make_ticket, make_flight):
    agent = make_user("agent")
    supervisor = make_user("supervisor")
    flight = make_flight("CM123")
    ticket = make_ticket("Q4K7MZ", flight=flight, email="ana@example.com")
    return ticket, agent, supervisor, flight


def _payload(**overrides) -> dict:
    body = {
        "tag_code": "BT-123456",
        "ticket_code": "Q4K7MZ",
        "description": "Black medium suitcase",
        "weight_kg": 18.5,
        "location": "PTY - Terminal 1",
    }
    body.update(overrides)
    return body


def test_agent_registers_bag_and_first_event(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    ticket, agent, _, flight = setup
    response = client.post(URL, json=_payload(), headers=auth_headers(agent))
    assert response.status_code == 201
    body = response.json()
    assert body["tag_code"] == "BT-123456"
    assert body["status"] == "registrado"
    assert body["ticket_code"] == "Q4K7MZ"
    assert body["passenger_name"] == ticket.passenger_name
    assert body["weight_kg"] == 18.5
    assert body["flight"]["id"] == flight.id  # the flight is the ticket's
    assert body["flight"]["departure_at"].endswith("Z")
    assert "owner_id" not in body and "ticket_id" not in body

    stored = db.query(Bag).one()
    assert stored.ticket_id == ticket.id
    events = db.query(BagEvent).filter_by(bag_id=body["id"]).all()
    assert len(events) == 1
    assert events[0].status == "registrado"
    assert events[0].location == "PTY - Terminal 1"
    assert events[0].created_by == agent.id
    # ADR-0004: the initial registration does not notify.
    assert db.query(Notification).count() == 0


def test_supervisor_can_register_and_defaults_apply(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, _, supervisor, _ = setup
    payload = _payload()
    del payload["weight_kg"], payload["location"]
    response = client.post(URL, json=payload, headers=auth_headers(supervisor))
    assert response.status_code == 201
    assert response.json()["weight_kg"] is None
    event = db.query(BagEvent).one()
    assert event.location == "Mostrador de registro"


def test_ticket_code_is_normalized(client: TestClient, setup, auth_headers) -> None:
    _, agent, *_ = setup
    response = client.post(
        URL, json=_payload(ticket_code=" q4k-7mz "), headers=auth_headers(agent)
    )
    assert response.status_code == 201
    assert response.json()["ticket_code"] == "Q4K7MZ"


def test_ca08_ticket_token_cannot_register_bag(
    client: TestClient, db: Session, setup, ticket_headers
) -> None:
    ticket, *_ = setup
    response = client.post(URL, json=_payload(), headers=ticket_headers(ticket))
    assert response.status_code == 401
    assert db.query(Bag).count() == 0


def test_unauthenticated_register_returns_401(client: TestClient, setup) -> None:
    assert client.post(URL, json=_payload()).status_code == 401


def test_authentication_is_checked_before_schema_validation(
    client: TestClient, setup
) -> None:
    assert client.post(URL, json={}).status_code == 401


@pytest.mark.parametrize(
    "tag_code", ["BT-12345", "BT-1234567", "XX-123456", "bt-123456", "BT-12345A", ""]
)
def test_ca09_invalid_tag_format_returns_422(
    client: TestClient, setup, auth_headers, tag_code: str
) -> None:
    _, agent, *_ = setup
    response = client.post(
        URL, json=_payload(tag_code=tag_code), headers=auth_headers(agent)
    )
    assert response.status_code == 422


def test_ca09_duplicate_tag_code_returns_409(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, *_ = setup
    assert (
        client.post(URL, json=_payload(), headers=auth_headers(agent)).status_code
        == 201
    )
    response = client.post(URL, json=_payload(), headers=auth_headers(agent))
    assert response.status_code == 409
    assert db.query(Bag).count() == 1
    assert db.query(BagEvent).count() == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"weight_kg": 0},
        {"weight_kg": -1},
        {"weight_kg": 1000},
        {"description": ""},
        {"description": "x" * 256},
        {"ticket_code": ""},
        {"ticket_code": "Q4K7M"},  # five characters
        {"ticket_code": "Q4K7M0"},  # `0` is not in the alphabet
        {"ticket_code": "Q4K7MZ" * 5},  # longer than the input limit
        {"location": ""},
    ],
)
def test_invalid_payload_returns_422(
    client: TestClient, setup, auth_headers, overrides: dict
) -> None:
    _, agent, *_ = setup
    response = client.post(URL, json=_payload(**overrides), headers=auth_headers(agent))
    assert response.status_code == 422


@pytest.mark.parametrize("removed", ["ticket_code", "tag_code", "description"])
def test_missing_required_field_returns_422(
    client: TestClient, setup, auth_headers, removed: str
) -> None:
    _, agent, *_ = setup
    payload = _payload()
    del payload[removed]
    assert (
        client.post(URL, json=payload, headers=auth_headers(agent)).status_code == 422
    )


def test_old_owner_fields_are_ignored_and_ticket_is_required(
    client: TestClient, setup, auth_headers
) -> None:
    _, agent, *_ = setup
    payload = _payload()
    del payload["ticket_code"]
    payload.update(owner_email="ana@example.com", flight_number="CM123")
    assert (
        client.post(URL, json=payload, headers=auth_headers(agent)).status_code == 422
    )


def test_unknown_ticket_returns_404_without_creating_anything(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, *_ = setup
    response = client.post(
        URL, json=_payload(ticket_code="ZZZZZZ"), headers=auth_headers(agent)
    )
    assert response.status_code == 404
    assert db.query(Bag).count() == 0


def test_unique_violation_race_maps_to_409(
    client: TestClient, db: Session, setup, auth_headers, monkeypatch
) -> None:
    """The pre-check passes but the DB unique constraint still protects BR-01."""
    from app.repositories import bag_repository

    _, agent, *_ = setup
    headers = auth_headers(agent)
    client.post(URL, json=_payload(), headers=headers)
    monkeypatch.setattr(bag_repository, "get_by_tag_code", lambda _db, _tag: None)
    response = client.post(URL, json=_payload(), headers=headers)
    assert response.status_code == 409
    assert db.query(Bag).count() == 1


def test_service_enforces_tag_code_format_without_the_schema(
    db: Session, setup
) -> None:
    from app.core.exceptions import BusinessRuleError
    from app.schemas.bag import BagCreate
    from app.services import bag_service

    _, agent, _, _ = setup
    data = BagCreate.model_construct(**_payload(tag_code="BT-ABCDEF"))
    with pytest.raises(BusinessRuleError):
        bag_service.register_bag(db, agent, data)
    assert db.query(Bag).count() == 0
