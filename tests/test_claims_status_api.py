"""RF-08: claim status changes (BR-07, BR-09, BR-10; CA-06, CA-07 claim part, CA-08)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import BagEvent, Claim, Notification


def _url(claim_id: int) -> str:
    return f"/api/v1/claims/{claim_id}/status"


@pytest.fixture
def setup(make_user, make_ticket, make_claim):
    ticket = make_ticket()
    agent = make_user("agent")
    claim = make_claim(ticket)
    return ticket, agent, claim


def test_agent_moves_claim_to_review_without_comment(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, claim = setup
    response = client.patch(
        _url(claim.id), json={"status": "en_revision"}, headers=auth_headers(agent)
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "en_revision"
    assert body["resolved_at"] is None
    assert body["resolution_note"] is None


def test_review_comment_is_optional_but_stored_when_given(
    client: TestClient, setup, auth_headers
) -> None:
    _, agent, claim = setup
    response = client.patch(
        _url(claim.id),
        json={"status": "en_revision", "comment": "  Checking with the airline.  "},
        headers=auth_headers(agent),
    )
    assert response.json()["resolution_note"] == "Checking with the airline."


@pytest.mark.parametrize("final_status", ["resuelto", "rechazado"])
def test_final_status_stores_comment_and_resolved_at(
    client: TestClient, db: Session, setup, auth_headers, final_status: str
) -> None:
    _, agent, claim = setup
    response = client.patch(
        _url(claim.id),
        json={"status": final_status, "comment": "Handled."},
        headers=auth_headers(agent),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == final_status
    assert body["resolution_note"] == "Handled."
    assert body["resolved_at"] is not None
    assert body["is_overdue"] is False


def test_supervisor_can_change_status(
    client: TestClient, make_user, setup, auth_headers
) -> None:
    _, _, claim = setup
    supervisor = make_user("supervisor")
    response = client.patch(
        _url(claim.id), json={"status": "en_revision"}, headers=auth_headers(supervisor)
    )
    assert response.status_code == 200


def test_review_then_resolve_keeps_last_comment(
    client: TestClient, setup, auth_headers
) -> None:
    _, agent, claim = setup
    headers = auth_headers(agent)
    client.patch(
        _url(claim.id),
        json={"status": "en_revision", "comment": "Looking into it."},
        headers=headers,
    )
    response = client.patch(
        _url(claim.id),
        json={"status": "resuelto", "comment": "Delivered to the passenger."},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["resolution_note"] == "Delivered to the passenger."


@pytest.mark.parametrize("final_status", ["resuelto", "rechazado"])
@pytest.mark.parametrize("comment", [None, "", "   "])
def test_ca06_final_status_without_comment_returns_422(
    client: TestClient,
    db: Session,
    setup,
    auth_headers,
    final_status: str,
    comment: str | None,
) -> None:
    _, agent, claim = setup
    payload: dict = {"status": final_status}
    if comment is not None:
        payload["comment"] = comment
    response = client.patch(_url(claim.id), json=payload, headers=auth_headers(agent))
    assert response.status_code == 422
    db.refresh(claim)
    assert claim.status == "abierto"
    assert claim.resolved_at is None
    assert db.query(Notification).count() == 0


@pytest.mark.parametrize("final_status", ["resuelto", "rechazado"])
@pytest.mark.parametrize("target", ["abierto", "en_revision", "resuelto", "rechazado"])
def test_final_claims_reject_every_transition_with_409(
    client: TestClient, setup, auth_headers, final_status: str, target: str
) -> None:
    _, agent, claim = setup
    headers = auth_headers(agent)
    client.patch(
        _url(claim.id),
        json={"status": final_status, "comment": "Done."},
        headers=headers,
    )
    response = client.patch(
        _url(claim.id), json={"status": target, "comment": "Again."}, headers=headers
    )
    assert response.status_code == 409


@pytest.mark.parametrize("target", ["abierto"])
def test_cannot_return_to_open_or_repeat_state_409(
    client: TestClient, setup, auth_headers, target: str
) -> None:
    _, agent, claim = setup
    headers = auth_headers(agent)
    assert (
        client.patch(
            _url(claim.id), json={"status": target}, headers=headers
        ).status_code
        == 409
    )
    client.patch(_url(claim.id), json={"status": "en_revision"}, headers=headers)
    assert (
        client.patch(
            _url(claim.id), json={"status": "abierto"}, headers=headers
        ).status_code
        == 409
    )
    repeat = client.patch(
        _url(claim.id), json={"status": "en_revision"}, headers=headers
    )
    assert repeat.status_code == 409


def test_ca07_exactly_one_notification_per_change_for_the_ticket(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    ticket, agent, claim = setup
    headers = auth_headers(agent)
    client.patch(_url(claim.id), json={"status": "en_revision"}, headers=headers)
    assert db.query(Notification).count() == 1
    client.patch(
        _url(claim.id), json={"status": "resuelto", "comment": "Done."}, headers=headers
    )
    notifications = db.query(Notification).order_by(Notification.id).all()
    assert len(notifications) == 2
    assert {n.ticket_id for n in notifications} == {ticket.id}
    assert all(n.related_claim_id == claim.id for n in notifications)
    assert all(n.related_bag_id == claim.bag_id for n in notifications)
    assert "Resuelto" in notifications[1].body
    assert "Done." in notifications[1].body


def test_ca07_rejected_changes_create_no_notification(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, claim = setup
    headers = auth_headers(agent)
    client.patch(_url(claim.id), json={"status": "abierto"}, headers=headers)  # 409
    client.patch(_url(claim.id), json={"status": "resuelto"}, headers=headers)  # 422
    assert db.query(Notification).count() == 0


def test_claim_change_does_not_touch_the_bag_or_its_history(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, claim = setup
    bag_status = claim.bag.status
    client.patch(
        _url(claim.id),
        json={"status": "resuelto", "comment": "Done."},
        headers=auth_headers(agent),
    )
    db.refresh(claim.bag)
    assert claim.bag.status == bag_status
    assert db.query(BagEvent).count() == 0


def test_closed_claim_frees_the_bag_for_a_new_claim(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    from app.schemas.claim import ClaimCreate
    from app.services import claim_service

    ticket, agent, claim = setup
    client.patch(
        _url(claim.id),
        json={"status": "rechazado", "comment": "Not applicable."},
        headers=auth_headers(agent),
    )
    data = ClaimCreate(bag_id=claim.bag_id, type="retrasada", description="Again")
    assert claim_service.create_claim(db, ticket, data).status == "abierto"


def test_ca08_ticket_token_cannot_change_claim_status(
    client: TestClient, db: Session, setup, ticket_headers
) -> None:
    ticket, _, claim = setup
    response = client.patch(
        _url(claim.id),
        json={"status": "resuelto", "comment": "I fixed it myself."},
        headers=ticket_headers(ticket),
    )
    assert response.status_code == 401
    db.refresh(claim)
    assert claim.status == "abierto"


def test_missing_claim_returns_404(client: TestClient, make_user, auth_headers) -> None:
    agent = make_user("agent")
    response = client.patch(
        _url(9999), json={"status": "en_revision"}, headers=auth_headers(agent)
    )
    assert response.status_code == 404


def test_unauthenticated_request_returns_401(client: TestClient) -> None:
    assert client.patch(_url(1), json={"status": "en_revision"}).status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"status": "cerrado"},
        {"status": "RESUELTO", "comment": "x"},
        {"status": "resuelto", "comment": "x" * 1001},
        {"status": "resuelto", "comment": 5},
    ],
)
def test_invalid_payload_returns_422_schema_error(
    client: TestClient, setup, auth_headers, payload: dict
) -> None:
    _, agent, claim = setup
    response = client.patch(_url(claim.id), json=payload, headers=auth_headers(agent))
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_comment_at_limit_is_accepted(client: TestClient, setup, auth_headers) -> None:
    _, agent, claim = setup
    response = client.patch(
        _url(claim.id),
        json={"status": "resuelto", "comment": "x" * 1000},
        headers=auth_headers(agent),
    )
    assert response.status_code == 200


def test_claim_row_is_updated_in_database(
    client: TestClient, db: Session, setup, auth_headers
) -> None:
    _, agent, claim = setup
    client.patch(
        _url(claim.id),
        json={"status": "rechazado", "comment": "No grounds."},
        headers=auth_headers(agent),
    )
    stored = db.get(Claim, claim.id)
    assert stored.status == "rechazado"
    assert stored.resolution_note == "No grounds."
    assert stored.resolved_at is not None
