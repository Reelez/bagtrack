"""RF-09: stored and SMTP notifications addressed to tickets (BR-09; CA-01, CA-07)."""

import logging
import smtplib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bag, Claim, Notification
from app.schemas.claim import ClaimCreate
from app.services import claim_service, mailer, notification_service

URL = "/api/v1/notifications"


def _claims(claim_id: int) -> str:
    return f"/api/v1/claims/{claim_id}/status"


def _bag_events(bag_id: int) -> str:
    return f"/api/v1/bags/{bag_id}/events"


def _claim_data(bag_id: int, type_: str = "retrasada") -> ClaimCreate:
    return ClaimCreate(bag_id=bag_id, type=type_, description="Missing")


@pytest.fixture
def failing_smtp(monkeypatch: pytest.MonkeyPatch):
    def _fail(*_args, **_kwargs) -> None:
        raise smtplib.SMTPConnectError(421, "mail server down")

    monkeypatch.setattr(mailer, "send_email", _fail)


def test_ca01_claim_creation_stores_one_notification_and_sends_one_email(
    client: TestClient,
    db: Session,
    outbox,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    ticket = make_ticket("Q4K7MZ", email="ana@example.com")
    bag = make_bag(ticket, status="retrasado")
    claim = claim_service.create_claim(db, ticket, _claim_data(bag.id))

    listing = client.get(URL, headers=auth_headers(make_user("agent"))).json()
    assert len(listing) == 1
    item = listing[0]
    assert item["ticket_code"] == "Q4K7MZ"
    assert item["recipient_email"] == "ana@example.com"
    assert item["related_claim_id"] == claim.id
    assert item["related_bag_id"] == bag.id
    assert item["sent_at"] is not None
    assert item["read_at"] is None
    assert len(outbox) == 1
    assert outbox[0]["to"] == "ana@example.com"
    assert outbox[0]["subject"] == item["subject"]
    assert outbox[0]["body"] == item["body"]


def test_ca07_bag_status_change_notifies_ticket_once_and_emails_once(
    client: TestClient,
    db: Session,
    outbox,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    ticket = make_ticket(email="owner@example.com")
    agent = make_user("agent")
    bag = make_bag(ticket)
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(agent),
    )
    assert response.status_code == 201
    stored = db.query(Notification).all()
    assert len(stored) == 1
    assert stored[0].ticket_id == ticket.id
    assert stored[0].sent_at is not None
    assert [m["to"] for m in outbox] == ["owner@example.com"]


def test_ca07_claim_status_change_notifies_ticket_once_and_emails_once(
    client: TestClient,
    db: Session,
    outbox,
    make_user,
    make_ticket,
    make_claim,
    auth_headers,
) -> None:
    ticket = make_ticket(email="ana@example.com")
    agent = make_user("agent", email="agent@example.com")
    claim = make_claim(ticket)
    response = client.patch(
        _claims(claim.id),
        json={"status": "resuelto", "comment": "Delivered."},
        headers=auth_headers(agent),
    )
    assert response.status_code == 200
    stored = db.query(Notification).all()
    assert len(stored) == 1
    assert stored[0].ticket_id == ticket.id
    assert stored[0].sent_at is not None
    assert [m["to"] for m in outbox] == ["ana@example.com"]
    assert "Delivered." in outbox[0]["body"]


def test_ca07_every_change_adds_exactly_one_notification_and_one_email(
    client: TestClient,
    db: Session,
    outbox,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    ticket = make_ticket(email="ana@example.com")
    agent = make_user("agent")
    bag = make_bag(ticket)
    headers = auth_headers(agent)
    steps = ("en_transito", "retrasado", "extraviado")
    for count, status in enumerate(steps, start=1):
        client.post(
            _bag_events(bag.id),
            json={"status": status, "location": "PTY"},
            headers=headers,
        )
        assert db.query(Notification).count() == count
        assert len(outbox) == count


def test_ca07_ticket_without_email_stores_the_notification_and_sends_nothing(
    client: TestClient,
    db: Session,
    outbox,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    ticket = make_ticket(email=None)
    bag = make_bag(ticket)
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(make_user("agent")),
    )
    assert response.status_code == 201
    stored = db.query(Notification).one()
    assert stored.ticket_id == ticket.id
    assert stored.sent_at is None
    assert outbox == []


def test_bag_registration_sends_no_notification_or_email(
    client: TestClient, db: Session, outbox, make_user, make_ticket, auth_headers
) -> None:
    make_ticket("Q4K7MZ", email="ana@example.com")
    agent = make_user("agent")
    response = client.post(
        "/api/v1/bags",
        json={
            "tag_code": "BT-123456",
            "ticket_code": "Q4K7MZ",
            "description": "Black suitcase",
        },
        headers=auth_headers(agent),
    )
    assert response.status_code == 201
    assert db.query(Notification).count() == 0
    assert outbox == []


def test_smtp_failure_on_bag_change_keeps_the_change_and_leaves_sent_at_null(
    client: TestClient,
    db: Session,
    failing_smtp,
    caplog: pytest.LogCaptureFixture,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    bag = make_bag(make_ticket(email="ana@example.com"))
    agent = make_user("agent")
    with caplog.at_level(logging.ERROR, logger="app.services.notification_service"):
        response = client.post(
            _bag_events(bag.id),
            json={"status": "en_transito", "location": "PTY"},
            headers=auth_headers(agent),
        )
    assert response.status_code == 201
    db.expire_all()
    assert db.get(Bag, bag.id).status == "en_transito"
    notifications = db.query(Notification).all()
    assert len(notifications) == 1
    assert notifications[0].sent_at is None
    assert any("Failed to send notification" in r.message for r in caplog.records)


def test_smtp_failure_on_claim_creation_keeps_the_claim(
    db: Session, failing_smtp, make_ticket, make_bag
) -> None:
    ticket = make_ticket(email="ana@example.com")
    bag = make_bag(ticket, status="extraviado")
    claim = claim_service.create_claim(db, ticket, _claim_data(bag.id, "extraviada"))
    assert claim.status == "abierto"
    assert db.query(Claim).count() == 1
    assert db.query(Notification).one().sent_at is None


def test_smtp_failure_on_claim_status_change_keeps_the_change(
    client: TestClient,
    db: Session,
    failing_smtp,
    make_user,
    make_ticket,
    make_claim,
    auth_headers,
) -> None:
    claim = make_claim(make_ticket(email="ana@example.com"))
    agent = make_user("agent")
    response = client.patch(
        _claims(claim.id),
        json={"status": "rechazado", "comment": "No grounds."},
        headers=auth_headers(agent),
    )
    assert response.status_code == 200
    db.expire_all()
    stored = db.get(Claim, claim.id)
    assert stored.status == "rechazado"
    assert stored.resolved_at is not None
    assert db.query(Notification).one().sent_at is None


def test_unexpected_error_while_sending_does_not_reach_the_client(
    client: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    def _boom(*_args, **_kwargs) -> None:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(mailer, "send_email", _boom)
    bag = make_bag(make_ticket(email="ana@example.com"))
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(make_user("agent")),
    )
    assert response.status_code == 201
    assert db.query(Notification).one().sent_at is None


def test_rejected_change_sends_nothing(
    client: TestClient,
    db: Session,
    outbox,
    make_user,
    make_ticket,
    make_bag,
    auth_headers,
) -> None:
    bag = make_bag(make_ticket(email="ana@example.com"), status="entregado")
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(make_user("agent")),
    )
    assert response.status_code == 409
    assert db.query(Notification).count() == 0
    assert outbox == []


def test_deliver_with_unknown_ticket_returns_false_and_logs(
    db: Session, outbox, make_ticket, make_bag
) -> None:
    ticket = make_ticket(email="ana@example.com")
    bag = make_bag(ticket)
    notification = Notification(
        ticket_id=ticket.id, subject="s", body="b", related_bag_id=bag.id
    )
    db.add(notification)
    db.commit()
    notification.ticket_id = 99999  # the ticket vanished before delivery
    assert notification_service.deliver(db, notification) is False
    assert outbox == []


def _add(db: Session, ticket, bag, subject: str) -> None:
    db.add(
        Notification(
            ticket_id=ticket.id, subject=subject, body="b", related_bag_id=bag.id
        )
    )


def test_staff_outbox_lists_every_ticket_newest_first(
    client: TestClient, db: Session, make_user, make_ticket, make_bag, auth_headers
) -> None:
    ana = make_ticket("AAAAAA")
    luis = make_ticket("BBBBBB")
    bag_a = make_bag(ana)
    bag_l = make_bag(luis)
    for index in range(3):
        _add(db, ana, bag_a, f"A{index}")
    _add(db, luis, bag_l, "L")
    db.commit()
    for role in ("agent", "supervisor"):
        response = client.get(URL, headers=auth_headers(make_user(role)))
        assert response.status_code == 200
        assert [n["subject"] for n in response.json()] == ["L", "A2", "A1", "A0"]


def test_staff_outbox_filters_by_normalized_ticket_code(
    client: TestClient, db: Session, make_user, make_ticket, make_bag, auth_headers
) -> None:
    ana = make_ticket("AAAAAA")
    luis = make_ticket("BBBBBB")
    _add(db, ana, make_bag(ana), "A")
    _add(db, luis, make_bag(luis), "L")
    db.commit()
    headers = auth_headers(make_user("agent"))
    response = client.get(URL, params={"ticket_code": "b-bb bbb"}, headers=headers)
    assert [n["subject"] for n in response.json()] == ["L"]
    unknown = client.get(URL, params={"ticket_code": "ZZZZZZ"}, headers=headers)
    assert unknown.status_code == 200
    assert unknown.json() == []
    invalid = client.get(URL, params={"ticket_code": "AB"}, headers=headers)
    assert invalid.status_code == 422


def test_get_notifications_exposes_contract_fields(
    client: TestClient, db: Session, make_user, make_ticket, make_bag, auth_headers
) -> None:
    ticket = make_ticket("Q4K7MZ", email="ana@example.com")
    _add(db, ticket, make_bag(ticket), "S")
    db.commit()
    item = client.get(URL, headers=auth_headers(make_user("agent"))).json()[0]
    assert set(item) == {
        "id",
        "ticket_code",
        "recipient_email",
        "subject",
        "body",
        "related_bag_id",
        "related_claim_id",
        "created_at",
        "sent_at",
        "read_at",
    }
    assert item["ticket_code"] == "Q4K7MZ"
    assert item["recipient_email"] == "ana@example.com"
    assert item["sent_at"] is None
    assert item["related_claim_id"] is None


def test_get_notifications_pagination(
    client: TestClient, db: Session, make_user, make_ticket, make_bag, auth_headers
) -> None:
    ana = make_ticket()
    bag = make_bag(ana)
    for index in range(3):
        _add(db, ana, bag, f"N{index}")
    db.commit()
    page = client.get(
        URL,
        params={"limit": 1, "offset": 1},
        headers=auth_headers(make_user("agent")),
    )
    assert [n["subject"] for n in page.json()] == ["N1"]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}])
def test_get_notifications_invalid_pagination_returns_422(
    client: TestClient, make_user, auth_headers, params: dict
) -> None:
    response = client.get(URL, params=params, headers=auth_headers(make_user("agent")))
    assert response.status_code == 422


def test_get_notifications_without_token_returns_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


def test_ticket_token_gets_401_on_the_outbox(
    client: TestClient, make_ticket, ticket_headers
) -> None:
    ticket = make_ticket()
    assert client.get(URL, headers=ticket_headers(ticket)).status_code == 401


def test_deliver_survives_a_failing_sent_at_commit(
    db: Session, outbox, make_ticket, make_bag, monkeypatch, caplog
) -> None:
    ticket = make_ticket(email="ana@example.com")
    bag = make_bag(ticket)
    notification = Notification(
        ticket_id=ticket.id, subject="s", body="b", related_bag_id=bag.id
    )
    db.add(notification)
    db.commit()

    def _boom() -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(db, "commit", _boom)
    assert notification_service.deliver(db, notification) is False
    assert "Failed to stamp sent_at" in caplog.text
