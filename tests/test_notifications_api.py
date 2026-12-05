"""RF-09: stored and SMTP notifications (BR-09; CA-01, CA-07)."""

import logging
import smtplib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bag, Claim, Notification
from app.services import mailer

URL = "/api/v1/notifications"


def _claims(claim_id: int) -> str:
    return f"/api/v1/claims/{claim_id}/status"


def _bag_events(bag_id: int) -> str:
    return f"/api/v1/bags/{bag_id}/events"


@pytest.fixture
def failing_smtp(monkeypatch: pytest.MonkeyPatch):
    def _fail(*_args, **_kwargs) -> None:
        raise smtplib.SMTPConnectError(421, "mail server down")

    monkeypatch.setattr(mailer, "send_email", _fail)


def test_ca01_claim_creation_stores_one_notification_and_sends_one_email(
    client: TestClient, db: Session, outbox, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger", email="ana@example.com")
    bag = make_bag(passenger, status="retrasado")
    headers = auth_headers(passenger)
    created = client.post(
        "/api/v1/claims",
        json={"bag_id": bag.id, "type": "retrasada", "description": "Missing"},
        headers=headers,
    )
    assert created.status_code == 201
    listing = client.get(URL, headers=headers).json()
    assert len(listing) == 1
    item = listing[0]
    assert item["user_id"] == passenger.id
    assert item["related_claim_id"] == created.json()["id"]
    assert item["related_bag_id"] == bag.id
    assert item["sent_at"] is not None
    assert item["read_at"] is None
    assert len(outbox) == 1
    assert outbox[0]["to"] == "ana@example.com"
    assert outbox[0]["subject"] == item["subject"]
    assert outbox[0]["body"] == item["body"]


def test_ca07_bag_status_change_notifies_owner_once_and_emails_once(
    client: TestClient, db: Session, outbox, make_user, make_bag, auth_headers
) -> None:
    owner = make_user("passenger", email="owner@example.com")
    agent = make_user("agent")
    bag = make_bag(owner)
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(agent),
    )
    assert response.status_code == 201
    stored = db.query(Notification).all()
    assert len(stored) == 1
    assert stored[0].user_id == owner.id
    assert stored[0].sent_at is not None
    assert [m["to"] for m in outbox] == ["owner@example.com"]


def test_ca07_claim_status_change_notifies_claimant_once_and_emails_once(
    client: TestClient, db: Session, outbox, make_user, make_claim, auth_headers
) -> None:
    passenger = make_user("passenger", email="ana@example.com")
    agent = make_user("agent", email="agent@example.com")
    claim = make_claim(passenger)
    response = client.patch(
        _claims(claim.id),
        json={"status": "resuelto", "comment": "Delivered."},
        headers=auth_headers(agent),
    )
    assert response.status_code == 200
    stored = db.query(Notification).all()
    assert len(stored) == 1
    assert stored[0].user_id == passenger.id
    assert stored[0].sent_at is not None
    assert [m["to"] for m in outbox] == ["ana@example.com"]
    assert "Delivered." in outbox[0]["body"]


def test_ca07_every_change_adds_exactly_one_notification_and_one_email(
    client: TestClient, db: Session, outbox, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    agent = make_user("agent")
    bag = make_bag(passenger)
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


def test_bag_registration_sends_no_notification_or_email(
    client: TestClient, db: Session, outbox, make_user, make_flight, auth_headers
) -> None:
    make_user("passenger", email="ana@example.com")
    make_flight("CM123")
    agent = make_user("agent")
    response = client.post(
        "/api/v1/bags",
        json={
            "tag_code": "BT-123456",
            "owner_email": "ana@example.com",
            "flight_number": "CM123",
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
    make_bag,
    auth_headers,
) -> None:
    owner = make_user("passenger")
    agent = make_user("agent")
    bag = make_bag(owner)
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
    client: TestClient, db: Session, failing_smtp, make_user, make_bag, auth_headers
) -> None:
    passenger = make_user("passenger")
    bag = make_bag(passenger, status="extraviado")
    response = client.post(
        "/api/v1/claims",
        json={"bag_id": bag.id, "type": "extraviada", "description": "Lost"},
        headers=auth_headers(passenger),
    )
    assert response.status_code == 201
    assert response.json()["status"] == "abierto"
    assert db.query(Claim).count() == 1
    assert db.query(Notification).one().sent_at is None


def test_smtp_failure_on_claim_status_change_keeps_the_change(
    client: TestClient, db: Session, failing_smtp, make_user, make_claim, auth_headers
) -> None:
    claim = make_claim(make_user("passenger"))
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
    make_bag,
    auth_headers,
) -> None:
    def _boom(*_args, **_kwargs) -> None:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(mailer, "send_email", _boom)
    owner = make_user("passenger")
    bag = make_bag(owner)
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(make_user("agent")),
    )
    assert response.status_code == 201
    assert db.query(Notification).one().sent_at is None


def test_rejected_change_sends_nothing(
    client: TestClient, db: Session, outbox, make_user, make_bag, auth_headers
) -> None:
    owner = make_user("passenger")
    bag = make_bag(owner, status="entregado")
    response = client.post(
        _bag_events(bag.id),
        json={"status": "en_transito", "location": "PTY"},
        headers=auth_headers(make_user("agent")),
    )
    assert response.status_code == 409
    assert db.query(Notification).count() == 0
    assert outbox == []


def test_deliver_with_unknown_recipient_returns_false_and_logs(
    db: Session, outbox, make_user, make_bag
) -> None:
    from app.services import notification_service

    owner = make_user("passenger")
    bag = make_bag(owner)
    notification = Notification(
        user_id=owner.id, subject="s", body="b", related_bag_id=bag.id
    )
    db.add(notification)
    db.commit()
    notification.user_id = 99999  # recipient vanished before delivery
    assert notification_service.deliver(db, notification) is False
    assert outbox == []


def test_get_notifications_returns_only_own_newest_first(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    ana = make_user("passenger")
    luis = make_user("passenger")
    bag_a = make_bag(ana)
    bag_l = make_bag(luis)
    for index in range(3):
        db.add(
            Notification(
                user_id=ana.id,
                subject=f"A{index}",
                body="b",
                related_bag_id=bag_a.id,
            )
        )
    db.add(
        Notification(user_id=luis.id, subject="L", body="b", related_bag_id=bag_l.id)
    )
    db.commit()
    response = client.get(URL, headers=auth_headers(ana))
    assert response.status_code == 200
    assert [n["subject"] for n in response.json()] == ["A2", "A1", "A0"]
    assert {n["user_id"] for n in response.json()} == {ana.id}


def test_get_notifications_exposes_contract_fields(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    ana = make_user("passenger")
    db.add(
        Notification(
            user_id=ana.id, subject="S", body="B", related_bag_id=make_bag(ana).id
        )
    )
    db.commit()
    item = client.get(URL, headers=auth_headers(ana)).json()[0]
    assert set(item) == {
        "id",
        "user_id",
        "subject",
        "body",
        "related_bag_id",
        "related_claim_id",
        "created_at",
        "sent_at",
        "read_at",
    }
    assert item["sent_at"] is None
    assert item["related_claim_id"] is None


@pytest.mark.parametrize("role", ["agent", "supervisor"])
def test_staff_only_see_their_own_notifications(
    client: TestClient, db: Session, make_user, make_bag, auth_headers, role: str
) -> None:
    passenger = make_user("passenger")
    db.add(
        Notification(
            user_id=passenger.id,
            subject="S",
            body="B",
            related_bag_id=make_bag(passenger).id,
        )
    )
    db.commit()
    staff = make_user(role)
    assert client.get(URL, headers=auth_headers(staff)).json() == []


def test_get_notifications_pagination(
    client: TestClient, db: Session, make_user, make_bag, auth_headers
) -> None:
    ana = make_user("passenger")
    bag = make_bag(ana)
    for index in range(3):
        db.add(
            Notification(
                user_id=ana.id, subject=f"N{index}", body="b", related_bag_id=bag.id
            )
        )
    db.commit()
    page = client.get(URL, params={"limit": 1, "offset": 1}, headers=auth_headers(ana))
    assert [n["subject"] for n in page.json()] == ["N1"]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}])
def test_get_notifications_invalid_pagination_returns_422(
    client: TestClient, make_user, auth_headers, params: dict
) -> None:
    response = client.get(
        URL, params=params, headers=auth_headers(make_user("passenger"))
    )
    assert response.status_code == 422


def test_get_notifications_without_token_returns_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


def test_deliver_survives_a_failing_sent_at_commit(
    db: Session, outbox, make_user, make_bag, monkeypatch, caplog
) -> None:
    from app.services import notification_service

    owner = make_user("passenger")
    bag = make_bag(owner)
    notification = Notification(
        user_id=owner.id, subject="s", body="b", related_bag_id=bag.id
    )
    db.add(notification)
    db.commit()

    def _boom() -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(db, "commit", _boom)
    assert notification_service.deliver(db, notification) is False
    assert "Failed to stamp sent_at" in caplog.text
