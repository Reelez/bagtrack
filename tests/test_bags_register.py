"""RF-02: bag registration (BR-01, BR-02, BR-10; CA-08 for POST /bags; CA-09)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Notification

URL = "/api/v1/bags"


@pytest.fixture
def setup(db: Session, make_user, make_flight):
    passenger = make_user("passenger", email="ana@example.com")
    agent = make_user("agent")
    supervisor = make_user("supervisor")
    flight = make_flight("CM123")
    return passenger, agent, supervisor, flight


def _payload(**overrides) -> dict:
    body = {
        "tag_code": "BT-123456",
        "owner_email": "ana@example.com",
        "flight_number": "CM123",
        "description": "Black medium suitcase",
        "weight_kg": 18.5,
        "location": "PTY - Terminal 1",
    }
    body.update(overrides)
    return body


def test_agent_registers_bag_and_first_event(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    passenger, agent, _, flight = setup
    response = client.post(URL, json=_payload(), headers=auth_headers(agent))
    assert response.status_code == 201
    body = response.json()
    assert body["tag_code"] == "BT-123456"
    assert body["status"] == "registrado"
    assert body["owner_id"] == passenger.id
    assert body["weight_kg"] == 18.5
    assert body["flight"]["id"] == flight.id
    assert body["flight"]["departure_at"].endswith("Z")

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


def test_ca08_passenger_cannot_register_bag(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    passenger, *_ = setup
    response = client.post(URL, json=_payload(), headers=auth_headers(passenger))
    assert response.status_code == 403
    assert db.query(Bag).count() == 0


def test_unauthenticated_register_returns_401(client: TestClient, setup) -> None:
    assert client.post(URL, json=_payload()).status_code == 401


def test_permission_is_checked_before_schema_validation(
    client: TestClient, setup, auth_headers
) -> None:
    passenger, *_ = setup
    response = client.post(URL, json={}, headers=auth_headers(passenger))
    assert response.status_code == 403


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
        {"owner_email": "not-an-email"},
        {"flight_number": ""},
        {"location": ""},
        {"departure_date": "04-12-2026"},
    ],
)
def test_invalid_payload_returns_422(
    client: TestClient, setup, auth_headers, overrides: dict
) -> None:
    _, agent, *_ = setup
    response = client.post(URL, json=_payload(**overrides), headers=auth_headers(agent))
    assert response.status_code == 422


def test_unknown_owner_or_flight_returns_404(
    client: TestClient, setup, auth_headers
) -> None:
    _, agent, *_ = setup
    headers = auth_headers(agent)
    assert (
        client.post(
            URL, json=_payload(owner_email="ghost@example.com"), headers=headers
        ).status_code
        == 404
    )
    assert (
        client.post(
            URL, json=_payload(flight_number="ZZ999"), headers=headers
        ).status_code
        == 404
    )


def test_owner_must_be_passenger(client: TestClient, setup, auth_headers) -> None:
    _, agent, supervisor, _ = setup
    response = client.post(
        URL, json=_payload(owner_email=supervisor.email), headers=auth_headers(agent)
    )
    assert response.status_code == 422
    assert "passenger" in response.json()["detail"]


def test_ambiguous_flight_needs_departure_date(
    client: TestClient, setup, make_flight, auth_headers
) -> None:
    _, agent, *_ = setup
    make_flight("CM123", departure_at=datetime(2026, 12, 5, 10, 0, tzinfo=UTC))
    headers = auth_headers(agent)

    ambiguous = client.post(URL, json=_payload(), headers=headers)
    assert ambiguous.status_code == 409

    resolved = client.post(
        URL, json=_payload(departure_date="2026-12-05"), headers=headers
    )
    assert resolved.status_code == 201
    assert resolved.json()["flight"]["departure_at"].startswith("2026-12-05")

    missing = client.post(
        URL,
        json=_payload(tag_code="BT-654321", departure_date="2026-01-01"),
        headers=headers,
    )
    assert missing.status_code == 404


def test_owner_email_lookup_is_case_insensitive(
    client: TestClient, setup, auth_headers
) -> None:
    _, agent, *_ = setup
    response = client.post(
        URL, json=_payload(owner_email="ANA@example.com"), headers=auth_headers(agent)
    )
    assert response.status_code == 201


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


def test_flight_number_is_trimmed_and_upper_cased(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, _, _ = setup
    response = client.post(
        URL, json=_payload(flight_number="  cm123 "), headers=auth_headers(agent)
    )
    assert response.status_code == 201
    assert response.json()["flight"]["number"] == "CM123"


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
