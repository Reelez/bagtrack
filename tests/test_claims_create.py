"""RF-05: claim creation (BR-04, BR-05, BR-06, BR-09, BR-10; CA-01, CA-02, CA-10)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Claim, Notification
from app.models.enums import BagStatus, ClaimType
from app.services.claim_service import is_eligible_for_claim

URL = "/api/v1/claims"


def _body(bag_id: int, type_: str = "retrasada", **extra) -> dict:
    return {
        "bag_id": bag_id,
        "type": type_,
        "description": "The bag did not arrive.",
        **extra,
    }


def test_ca01_passenger_claims_delayed_bag_and_gets_one_notification(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="retrasado")
    response = client.post(URL, json=_body(bag.id), headers=auth_headers(passenger))
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "abierto"
    assert body["bag_id"] == bag.id
    assert body["bag_tag_code"] == bag.tag_code
    assert body["claimant_id"] == passenger.id
    assert body["type"] == "retrasada"
    assert body["resolution_note"] is None
    assert body["resolved_at"] is None
    assert body["is_overdue"] is False
    assert body["created_at"].endswith("Z") or body["created_at"].endswith("+00:00")
    notifications = db.query(Notification).all()
    assert len(notifications) == 1
    assert notifications[0].user_id == passenger.id
    assert notifications[0].related_claim_id == body["id"]
    assert notifications[0].related_bag_id == bag.id


def test_ca02_claim_on_registered_bag_is_rejected_with_422(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="registrado")
    response = client.post(URL, json=_body(bag.id), headers=auth_headers(passenger))
    assert response.status_code == 422
    assert "detail" in response.json()
    assert db.query(Claim).count() == 0
    assert db.query(Notification).count() == 0


@pytest.mark.parametrize(
    ("bag_status", "claim_type", "expected"),
    [
        ("retrasado", "retrasada", 201),
        ("retrasado", "extraviada", 201),
        ("extraviado", "extraviada", 201),
        ("extraviado", "danada", 201),
        ("llegado", "danada", 201),
        ("entregado", "danada", 201),
        ("llegado", "retrasada", 422),
        ("entregado", "extraviada", 422),
        ("registrado", "danada", 422),
        ("en_transito", "retrasada", 422),
        ("en_transito", "danada", 422),
    ],
)
def test_br05_eligibility_matrix(
    client: TestClient,
    make_user,
    make_bag,
    auth_headers,
    bag_status: str,
    claim_type: str,
    expected: int,
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status=bag_status)
    response = client.post(
        URL, json=_body(bag.id, claim_type), headers=auth_headers(passenger)
    )
    assert response.status_code == expected


def test_ca10_second_open_claim_on_same_bag_returns_409(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="extraviado")
    headers = auth_headers(passenger)
    assert client.post(URL, json=_body(bag.id), headers=headers).status_code == 201
    second = client.post(URL, json=_body(bag.id, "extraviada"), headers=headers)
    assert second.status_code == 409
    assert db.query(Claim).count() == 1
    assert db.query(Notification).count() == 1


def test_ca10_claim_in_review_also_blocks_a_new_claim(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="retrasado")
    headers = auth_headers(passenger)
    first = client.post(URL, json=_body(bag.id), headers=headers).json()
    db.get(Claim, first["id"]).status = "en_revision"
    db.commit()
    assert client.post(URL, json=_body(bag.id), headers=headers).status_code == 409


@pytest.mark.parametrize("final_status", ["resuelto", "rechazado"])
def test_br06_new_claim_allowed_after_previous_one_is_closed(
    client: TestClient,
    db: Session,
    make_user,
    make_bag,
    auth_headers,
    final_status: str,
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="retrasado")
    headers = auth_headers(passenger)
    first = client.post(URL, json=_body(bag.id), headers=headers).json()
    claim = db.get(Claim, first["id"])
    claim.status = final_status
    claim.resolved_at = datetime.now(UTC)
    db.commit()
    assert client.post(URL, json=_body(bag.id), headers=headers).status_code == 201


def test_br04_claim_on_another_passengers_bag_returns_404(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    owner = make_user("passenger")
    other = make_user("passenger")
    bag = make_bag(owner, status="retrasado")
    response = client.post(URL, json=_body(bag.id), headers=auth_headers(other))
    assert response.status_code == 404
    assert db.query(Claim).count() == 0


def test_claim_on_missing_bag_returns_404(
    client: TestClient, make_user, auth_headers
) -> None:
    passenger = make_user("passenger")
    response = client.post(URL, json=_body(9999), headers=auth_headers(passenger))
    assert response.status_code == 404


@pytest.mark.parametrize("role", ["agent", "supervisor"])
def test_br10_staff_cannot_create_claims(
    client: TestClient, make_user, make_bag, auth_headers, role: str
) -> None:
    owner = make_user("passenger")
    bag = make_bag(owner, status="retrasado")
    staff = make_user(role)
    response = client.post(URL, json=_body(bag.id), headers=auth_headers(staff))
    assert response.status_code == 403


def test_unauthenticated_request_returns_401(client: TestClient) -> None:
    assert client.post(URL, json=_body(1)).status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"type": "retrasada", "description": "x"},
        {"bag_id": 1, "description": "x"},
        {"bag_id": 1, "type": "retrasada"},
        {"bag_id": 1, "type": "perdida", "description": "x"},
        {"bag_id": 1, "type": "retrasada", "description": "   "},
        {"bag_id": 1, "type": "retrasada", "description": "x" * 1001},
        {"bag_id": "abc", "type": "retrasada", "description": "x"},
    ],
)
def test_invalid_payload_returns_422(
    client: TestClient, make_user, auth_headers, payload: dict
) -> None:
    passenger = make_user("passenger")
    response = client.post(URL, json=payload, headers=auth_headers(passenger))
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_description_at_limit_is_accepted_and_trimmed(
    client: TestClient, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="retrasado")
    response = client.post(
        URL,
        json={**_body(bag.id), "description": f"  {'x' * 1000}  "},
        headers=auth_headers(passenger),
    )
    assert response.status_code == 201
    assert response.json()["description"] == "x" * 1000


def test_unit_is_eligible_for_claim_accepts_strings() -> None:
    assert is_eligible_for_claim("retrasado", ClaimType.RETRASADA)
    assert is_eligible_for_claim(BagStatus.LLEGADO, ClaimType.DANADA)
    assert not is_eligible_for_claim(BagStatus.LLEGADO, ClaimType.RETRASADA)


def test_ca10_concurrent_duplicate_is_caught_by_partial_unique_index(
    client: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    make_user,
    make_bag,
    auth_headers,
) -> None:
    from app.repositories import claim_repository

    passenger = make_user("passenger")
    bag = make_bag(passenger, status="retrasado")
    headers = auth_headers(passenger)
    assert client.post(URL, json=_body(bag.id), headers=headers).status_code == 201
    # Simulate the race: the pre-check misses the claim created by another request.
    monkeypatch.setattr(claim_repository, "get_open_for_bag", lambda *_a: None)
    response = client.post(URL, json=_body(bag.id), headers=headers)
    assert response.status_code == 409
    assert db.query(Claim).count() == 1
    assert db.query(Notification).count() == 1
