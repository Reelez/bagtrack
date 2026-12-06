"""C1: notification texts use readable Spanish labels, not raw enum values."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.labels import (
    BAG_STATUS_LABELS,
    CLAIM_STATUS_LABELS,
    CLAIM_TYPE_LABELS,
    bag_status_label,
)
from app.models.enums import BagStatus, ClaimStatus, ClaimType
from app.schemas.claim import ClaimCreate
from app.services import claim_service


def test_every_enum_value_has_a_label() -> None:
    assert set(BAG_STATUS_LABELS) == {s.value for s in BagStatus}
    assert set(CLAIM_STATUS_LABELS) == {s.value for s in ClaimStatus}
    assert set(CLAIM_TYPE_LABELS) == {t.value for t in ClaimType}


def test_unknown_value_falls_back_to_itself() -> None:
    assert bag_status_label("otro") == "otro"


def test_bag_status_notification_uses_label(
    client: TestClient, db: Session, make_user, make_ticket, make_bag, auth_headers
) -> None:
    agent = make_user("agent")
    bag = make_bag(make_ticket(), status="registrado")
    response = client.post(
        f"/api/v1/bags/{bag.id}/events",
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(agent),
    )
    assert response.status_code == 201
    body = client.get("/api/v1/notifications", headers=auth_headers(agent)).json()[0][
        "body"
    ]
    assert "'En tránsito'" in body
    assert "en_transito" not in body


def test_claim_notifications_use_labels(
    client: TestClient, db: Session, make_user, make_ticket, make_bag, auth_headers
) -> None:
    agent = make_user("agent")
    ticket = make_ticket()
    bag = make_bag(ticket, status="extraviado")
    claim = claim_service.create_claim(
        db, ticket, ClaimCreate(bag_id=bag.id, type="danada", description="Broken")
    )
    client.patch(
        f"/api/v1/claims/{claim.id}/status",
        json={"status": "en_revision"},
        headers=auth_headers(agent),
    )
    bodies = [
        n["body"]
        for n in client.get("/api/v1/notifications", headers=auth_headers(agent)).json()
    ]
    assert any("(dañada)" in b and "'Abierto'" in b for b in bodies)
    assert any("'En revisión'" in b for b in bodies)
    assert not any(
        "danada" in b or "en_revision" in b or "abierto" in b for b in bodies
    )
