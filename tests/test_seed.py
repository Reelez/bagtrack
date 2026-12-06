"""RF-11: simulated data loader (`python -m app.seed`)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import seed
from app.core.tickets import hash_cedula
from app.models import Bag, BagEvent, Claim, Flight, Notification, Ticket, User
from app.models.enums import BagStatus, ClaimStatus, UserRole
from app.services import bag_state, claim_state, dashboard_service

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _counts(db: Session) -> dict[str, int]:
    return {
        model.__name__: _count(db, model)
        for model in (User, Flight, Ticket, Bag, BagEvent, Claim, Notification)
    }


@pytest.fixture
def seeded(db: Session) -> seed.SeedReport:
    return seed.run(db, now=NOW)


def test_seed_creates_staff_users_of_both_roles(db: Session, seeded) -> None:
    roles = set(db.scalars(select(User.role)))
    assert roles == {role.value for role in UserRole}
    assert _count(db, User) == len(seed.USERS) == seeded.users


def test_seed_stores_passwords_hashed(db: Session, seeded) -> None:
    for user in db.scalars(select(User)):
        assert user.password_hash != seed.DEMO_PASSWORD
        assert user.password_hash.startswith("$2")


def test_seed_loads_flights_bags_events_and_claims(db: Session, seeded) -> None:
    assert _count(db, Flight) == len(seed.FLIGHTS)
    assert _count(db, Ticket) == len(seed.TICKETS) == seeded.tickets
    assert _count(db, Bag) == len(seed.BAGS) == seeded.bags
    assert _count(db, BagEvent) == seeded.events
    assert _count(db, Claim) == seeded.claims
    assert _count(db, Notification) == seeded.notifications


def test_seed_covers_every_bag_and_claim_status(db: Session, seeded) -> None:
    assert set(db.scalars(select(Bag.status))) == {s.value for s in BagStatus}
    assert set(db.scalars(select(Claim.status))) == {s.value for s in ClaimStatus}


def test_seed_is_idempotent(db: Session, seeded) -> None:
    before = _counts(db)

    second = seed.run(db, now=NOW + timedelta(days=1))

    assert _counts(db) == before
    assert second.skipped_bags == len(seed.BAGS)
    assert (second.users, second.bags, second.claims, second.notifications) == (
        0,
        0,
        0,
        0,
    )


def test_seed_bag_histories_follow_br_03_and_match_current_status(
    db: Session, seeded
) -> None:
    for bag in db.scalars(select(Bag)):
        events = list(
            db.scalars(
                select(BagEvent)
                .where(BagEvent.bag_id == bag.id)
                .order_by(BagEvent.created_at, BagEvent.id)
            )
        )
        assert events[0].status == BagStatus.REGISTRADO.value
        assert events[-1].status == bag.status
        for previous, current in zip(events, events[1:], strict=False):
            assert bag_state.can_transition(previous.status, current.status)


def test_seed_claims_are_consistent(db: Session, seeded) -> None:
    for claim in db.scalars(select(Claim)):
        assert claim.ticket_id == claim.bag.ticket_id
        closed = claim_state.requires_comment(claim.status)
        assert (claim.resolved_at is not None) == closed
        if closed:
            assert claim.resolution_note


def test_seed_notifications_are_delivered_only_to_tickets_with_email_and_one_per_change(
    db: Session, seeded
) -> None:
    notifications = list(db.scalars(select(Notification)))
    assert all((n.sent_at is not None) == bool(n.ticket.email) for n in notifications)
    assert any(n.sent_at is None for n in notifications)
    assert any(n.sent_at is not None for n in notifications)
    bag_changes = _count(db, BagEvent) - _count(db, Bag)  # registration is silent
    claim_changes = sum(
        1 + len(spec.claim.steps) for spec in seed.BAGS if spec.claim is not None
    )
    assert len(notifications) == bag_changes + claim_changes


def test_seed_includes_overdue_claims_visible_in_dashboard(db: Session, seeded) -> None:
    result = dashboard_service.get_dashboard(db, now=NOW)

    assert result.overdue_claims.count >= 2
    assert all(item.hours_open > 48 for item in result.overdue_claims.items)
    assert all(
        item.status in {"abierto", "en_revision"}
        for item in result.overdue_claims.items
    )
    assert result.open_claims > result.overdue_claims.count  # one recent open claim


@pytest.mark.parametrize(
    ("key", "role"),
    [("agent1", "agent"), ("agent2", "agent"), ("supervisor", "supervisor")],
)
def test_seeded_users_can_log_in(
    client: TestClient, seeded, key: str, role: str
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": f"{key}@example.com", "password": seed.DEMO_PASSWORD},
    )

    assert response.status_code == 200
    assert response.json()["user"]["role"] == role


def test_seeded_supervisor_reads_the_dashboard(client: TestClient, db: Session) -> None:
    seed.run(db)  # real clock: claims are 72, 60 and 90 hours old
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "supervisor@example.com", "password": seed.DEMO_PASSWORD},
    ).json()["access_token"]

    response = client.get(
        "/api/v1/dashboard", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["overdue_claims"]["count"] == 2


def test_seed_ticket_codes_and_cedulas_are_valid_and_unique() -> None:
    from app.core.tickets import normalize_cedula, normalize_ticket_code

    codes = [spec.code for spec in seed.TICKETS]
    assert len(set(codes)) == len(codes)
    for spec in seed.TICKETS:
        assert normalize_ticket_code(spec.code) == spec.code
        assert normalize_cedula(spec.cedula)


def test_seeded_tickets_store_only_the_hmac_of_the_cedula(db: Session, seeded) -> None:
    for spec in seed.TICKETS:
        ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == spec.code))
        assert ticket is not None
        assert ticket.cedula_hash == hash_cedula(spec.cedula)
        assert spec.cedula not in ticket.cedula_hash
        assert ticket.flight.number == spec.flight
        assert ticket.email == spec.email


def test_seeded_bags_belong_to_the_tickets_of_their_owner(
    client: TestClient, seeded
) -> None:
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "agent1@example.com", "password": seed.DEMO_PASSWORD},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    for spec in seed.TICKETS:
        bags = client.get(
            "/api/v1/bags", params={"ticket_code": spec.code}, headers=headers
        ).json()
        expected = {
            b.tag_code
            for b in seed.BAGS
            if (b.owner, b.flight) == (spec.owner, spec.flight)
        }
        assert {b["tag_code"] for b in bags} == expected
        assert all(b["flight"]["number"] == spec.flight for b in bags)
    outbox = client.get(
        "/api/v1/notifications", params={"ticket_code": "K7ANA2"}, headers=headers
    ).json()
    assert outbox


def test_reset_recreates_seed_bags_without_duplicates(db: Session, seeded) -> None:
    before = _counts(db)

    report = seed.run(db, reset=True, now=NOW)

    assert report.removed_bags == len(seed.BAGS)
    assert report.bags == len(seed.BAGS)
    assert report.users == 0
    assert _counts(db) == before


def test_reset_keeps_data_that_is_not_part_of_the_seed(
    db: Session, seeded, make_ticket, make_bag
) -> None:
    mine = make_bag(make_ticket(), tag_code="BT-777777")

    seed.run(db, reset=True, now=NOW)

    assert db.scalar(select(Bag).where(Bag.id == mine.id)) is not None


def test_reset_on_empty_database_just_loads(db: Session) -> None:
    report = seed.run(db, reset=True, now=NOW)
    assert report.removed_bags == 0
    assert report.bags == len(seed.BAGS)


def test_seed_rolls_back_on_failure(db: Session, monkeypatch) -> None:
    def _boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(seed, "_create_bag", _boom)

    with pytest.raises(RuntimeError):
        seed.run(db, now=NOW)

    assert _counts(db) == dict.fromkeys(_counts(db), 0)


def test_naive_clock_is_treated_as_utc(db: Session) -> None:
    report = seed.run(db, now=NOW.replace(tzinfo=None))
    assert report.bags == len(seed.BAGS)


def test_main_runs_against_the_configured_database(
    db: Session, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    class _Factory:
        def __call__(self):
            return self

        def __enter__(self):
            return db

        def __exit__(self, *_exc):
            return False

    monkeypatch.setattr(seed, "get_session_factory", lambda: _Factory())

    assert seed.main([]) == 0
    assert seed.main(["--reset"]) == 0

    output = capsys.readouterr().out
    assert "Seed complete" in output
    assert _count(db, Bag) == len(seed.BAGS)
