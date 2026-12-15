"""RF-11: simulated data loader (`python -m app.seed`)."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import seed
from app.core.tickets import (
    TICKET_CODE_PATTERN,
    hash_cedula,
    mask_cedula,
    normalize_cedula,
    normalize_ticket_code,
)
from app.models import Bag, BagEvent, Claim, Flight, Notification, Ticket, User
from app.models.enums import BagStatus, ClaimStatus, ClaimType, UserRole
from app.services import bag_state, claim_state, dashboard_service

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _expected_overdue() -> int:
    """Open or in-review claims older than 48 hours, from the specs alone."""
    return sum(
        1
        for spec in seed.BAGS
        if spec.claim is not None
        and spec.claim.created_hours_ago > 48
        and (spec.claim.steps[-1].status if spec.claim.steps else ClaimStatus.ABIERTO)
        in (ClaimStatus.ABIERTO, ClaimStatus.EN_REVISION)
    )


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
        assert bag.created_at == events[0].created_at
        for previous, current in zip(events, events[1:], strict=False):
            assert bag_state.can_transition(previous.status, current.status)
            assert previous.created_at < current.created_at


def test_seed_routes_have_a_location_on_every_event(db: Session, seeded) -> None:
    for event in db.scalars(select(BagEvent)):
        assert event.location.strip()
        assert " - " in event.location  # "<airport> - <place>"
    bag = db.scalar(select(Bag).where(Bag.tag_code == "BT-900005"))
    route = list(
        db.scalars(
            select(BagEvent.location)
            .where(BagEvent.bag_id == bag.id)
            .order_by(BagEvent.created_at)
        )
    )
    assert route == [
        "MIA - Mostrador de registro",
        "MIA - Carga en aeronave AA404",
        "PTY - Sala de llegadas, banda 3",
    ]


def test_seed_events_happen_before_the_claims_that_follow_them(
    db: Session, seeded
) -> None:
    for claim in db.scalars(select(Claim)):
        first_event = db.scalar(
            select(func.min(BagEvent.created_at)).where(BagEvent.bag_id == claim.bag_id)
        )
        assert claim.created_at > first_event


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

    assert result.overdue_claims.count == _expected_overdue() == 5
    assert all(item.hours_open > 48 for item in result.overdue_claims.items)
    assert all(
        item.status in {"abierto", "en_revision"}
        for item in result.overdue_claims.items
    )
    assert result.open_claims == 7  # five overdue and two recent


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
    seed.run(db)  # real clock: the overdue claims are well past 48 hours
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "supervisor@example.com", "password": seed.DEMO_PASSWORD},
    ).json()["access_token"]

    response = client.get(
        "/api/v1/dashboard", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["overdue_claims"]["count"] == _expected_overdue()


def test_seed_ticket_codes_and_cedulas_are_valid_and_unique() -> None:
    codes = [spec.code for spec in seed.TICKETS]
    cedulas = [normalize_cedula(spec.cedula) for spec in seed.TICKETS]
    assert len(seed.TICKETS) == 21
    assert len(set(codes)) == len(set(cedulas)) == len(codes)
    for spec in seed.TICKETS:
        assert normalize_ticket_code(spec.code) == spec.code
        assert spec.scenario
    assert {"PA1234567", "PB2345678", "PC3456789"} <= {t.cedula for t in seed.TICKETS}
    assert any(t.email for t in seed.TICKETS)
    assert any(not t.email for t in seed.TICKETS)


def test_every_seeded_bag_points_to_a_seeded_ticket_and_flight() -> None:
    codes = {spec.code for spec in seed.TICKETS}
    flights = {spec.number for spec in seed.FLIGHTS}
    assert {spec.ticket for spec in seed.BAGS} <= codes
    assert {spec.flight for spec in seed.TICKETS} <= flights
    assert len({spec.tag_code for spec in seed.BAGS}) == len(seed.BAGS)


def test_seeded_tickets_store_only_the_hmac_of_the_cedula(db: Session, seeded) -> None:
    for spec in seed.TICKETS:
        ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == spec.code))
        assert ticket is not None
        assert ticket.cedula_hash == hash_cedula(spec.cedula)
        assert len(ticket.cedula_hash) == 64
        assert normalize_cedula(spec.cedula) not in ticket.cedula_hash
        assert ticket.cedula_hash != normalize_cedula(spec.cedula)
        assert ticket.flight.number == spec.flight
        assert ticket.email == spec.email
        assert ticket.passenger_name == spec.passenger_name


def test_seed_never_writes_a_cedula_in_clear(db: Session, seeded) -> None:
    dump = " ".join(
        str(value)
        for model in (Ticket, Notification, Claim, Bag, BagEvent)
        for row in db.scalars(select(model))
        for value in vars(row).values()
    )
    for spec in seed.TICKETS:
        assert spec.cedula not in dump
        assert normalize_cedula(spec.cedula) not in dump


def test_seed_rehashes_a_ticket_when_the_key_changed(db: Session, seeded) -> None:
    ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == "Q4K7MZ"))
    ticket.cedula_hash = "0" * 64
    db.commit()

    report = seed.run(db, now=NOW)

    assert report.rehashed == 1
    db.refresh(ticket)
    assert ticket.cedula_hash == hash_cedula("PA1234567")
    assert seed.run(db, now=NOW).rehashed == 0


def test_seeded_tickets_store_the_masked_passport(db: Session, seeded) -> None:
    for spec in seed.TICKETS:
        ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == spec.code))
        assert ticket is not None
        assert ticket.passport_masked == mask_cedula(normalize_cedula(spec.cedula))
        assert ticket.passport_masked.endswith(normalize_cedula(spec.cedula)[-4:])
        assert normalize_cedula(spec.cedula) != ticket.passport_masked


def test_seed_backfills_the_masked_passport_idempotently(db: Session, seeded) -> None:
    db.execute(update(Ticket).values(passport_masked=None))
    db.commit()

    report = seed.run(db, now=NOW)

    assert report.masked == len(seed.TICKETS)
    assert report.tickets == 0
    ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == "MAL3TA"))
    db.refresh(ticket)
    assert ticket.passport_masked == "*****0003"
    assert seed.run(db, now=NOW).masked == 0


@pytest.mark.parametrize("spec", seed.TICKETS, ids=lambda spec: spec.code)
def test_lookup_works_with_every_seeded_ticket(
    client: TestClient, seeded, spec: seed.TicketSpec
) -> None:
    response = client.post(
        "/api/v1/tracking/lookup",
        json={"ticket_code": spec.code.lower(), "cedula": spec.cedula},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ticket"]["passenger_name"] == spec.passenger_name
    assert body["ticket"]["flight"]["number"] == spec.flight
    assert body["ticket"]["email_notifications"] is bool(spec.email)
    expected = {b.tag_code for b in seed.BAGS if b.ticket == spec.code}
    assert {b["tag_code"] for b in body["bags"]} == expected


def test_lookup_with_a_wrong_cedula_is_the_same_as_an_unknown_ticket(
    client: TestClient, seeded
) -> None:
    wrong = client.post(
        "/api/v1/tracking/lookup",
        json={"ticket_code": "Q4K7MZ", "cedula": "8-999-9999"},
    )
    unknown = client.post(
        "/api/v1/tracking/lookup",
        json={"ticket_code": "ZZZZZZ", "cedula": "PA1234567"},
    )

    assert wrong.status_code == unknown.status_code == 404
    assert wrong.json() == unknown.json()


def test_seeded_tracking_shows_the_route_and_the_claim_of_a_bag(
    client: TestClient, seeded
) -> None:
    token = client.post(
        "/api/v1/tracking/lookup",
        json={"ticket_code": "R5N8PA", "cedula": "PB2345678"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    (bag,) = client.get("/api/v1/tracking/bags", headers=headers).json()
    detail = client.get(f"/api/v1/tracking/bags/{bag['id']}", headers=headers).json()
    claims = client.get("/api/v1/tracking/claims", headers=headers).json()

    assert bag["status"] == "retrasado"
    assert bag["open_claim_id"] == claims[0]["id"]
    assert [e["status"] for e in detail["events"]] == [
        "registrado",
        "en_transito",
        "retrasado",
    ]
    assert detail["events"][-1]["location"] == "PTY - Sala de llegadas"
    assert [(c["type"], c["status"]) for c in claims] == [("retrasada", "abierto")]


def test_seeded_bags_belong_to_their_tickets_in_the_staff_api(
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
        expected = {b.tag_code for b in seed.BAGS if b.ticket == spec.code}
        assert {b["tag_code"] for b in bags} == expected
        assert all(b["flight"]["number"] == spec.flight for b in bags)
    outbox = client.get(
        "/api/v1/notifications", params={"ticket_code": "Q4K7MZ"}, headers=headers
    ).json()
    assert outbox
    assert all(item["recipient_email"] == "ana.perez@example.com" for item in outbox)


def test_seeded_agent_cannot_read_the_dashboard_but_the_supervisor_can(
    client: TestClient, db: Session
) -> None:
    seed.run(db)

    def _token(key: str) -> dict[str, str]:
        token = client.post(
            "/api/v1/auth/login",
            json={"email": f"{key}@example.com", "password": seed.DEMO_PASSWORD},
        ).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/dashboard", headers=_token("agent2")).status_code == 403
    assert (
        client.get("/api/v1/dashboard", headers=_token("supervisor")).status_code == 200
    )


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
    assert "Q4K7MZ" in output
    assert "PA1234567" in output
    assert _count(db, Bag) == len(seed.BAGS)


def test_flagship_ticket_has_three_bags_in_three_phases_and_no_claims(
    db: Session, seeded
) -> None:
    ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == "MAL3TA"))
    assert ticket is not None
    assert ticket.cedula_hash == hash_cedula("PM3000003")
    bags = list(db.scalars(select(Bag).where(Bag.ticket_id == ticket.id)))
    assert len(bags) == 3
    assert {bag.status for bag in bags} == {"entregado", "llegado", "retrasado"}
    assert _count(db, Claim) == seeded.claims
    assert not list(db.scalars(select(Claim).where(Claim.ticket_id == ticket.id)))
    for bag in bags:
        events = list(
            db.scalars(
                select(BagEvent)
                .where(BagEvent.bag_id == bag.id)
                .order_by(BagEvent.created_at)
            )
        )
        assert len(events) >= 3  # check-in, loaded and at least the arrival
        assert events[0].status == "registrado" and events[1].status == "en_transito"
        assert events[-1].status == bag.status
        assert all(event.note for event in events)


# --- Ten random demo passengers (issue #98) ---------------------------------

RANDOM_CODES = [p.ticket.code for p in seed.RANDOM_PASSENGERS]


def test_random_plan_is_deterministic_and_pure() -> None:
    assert seed.plan_random_bags() == seed.plan_random_bags()
    assert seed.plan_random_bags(seed.RANDOM_PLAN_SEED) == seed.RANDOM_BAGS
    assert seed.plan_random_bags(1) != seed.plan_random_bags(2)


def test_random_passengers_are_ten_unique_and_valid() -> None:
    assert len(seed.RANDOM_PASSENGERS) == 10
    tickets = [p.ticket for p in seed.RANDOM_PASSENGERS]
    assert len({t.code for t in tickets}) == 10
    assert len({normalize_cedula(t.cedula) for t in tickets}) == 10
    for ticket in tickets:
        assert re.fullmatch(TICKET_CODE_PATTERN, ticket.code)
        assert re.fullmatch(r"[A-Z][A-Z0-9]{7,8}", ticket.cedula)
        assert ticket.scenario
    assert any(t.email for t in tickets)
    assert any(not t.email for t in tickets)
    assert {t.flight for t in tickets} <= {f.number for f in seed.FLIGHTS}
    assert len({f.number for f in seed.FLIGHTS}) == len(seed.FLIGHTS) == 10


def test_every_random_passenger_has_one_to_three_bags() -> None:
    for code in RANDOM_CODES:
        count = sum(1 for spec in seed.RANDOM_BAGS if spec.ticket == code)
        assert 1 <= count <= 3
    assert {spec.ticket for spec in seed.RANDOM_BAGS} == set(RANDOM_CODES)


def test_random_tag_codes_are_unique_and_do_not_collide_with_core_bags() -> None:
    tags = [spec.tag_code for spec in seed.BAGS]
    assert len(set(tags)) == len(tags)
    assert all(re.fullmatch(r"BT-92\d{4}", spec.tag_code) for spec in seed.RANDOM_BAGS)
    assert not {s.tag_code for s in seed.RANDOM_BAGS} & {
        s.tag_code for s in seed.BAGS if s not in seed.RANDOM_BAGS
    }


def _status_at(spec: seed.BagSpec, hours_ago: float) -> str:
    """The bag status at a moment: the latest event not newer than it."""
    past = [e for e in spec.route if e.hours_ago >= hours_ago]
    return past[-1].status.value


def test_random_bags_cover_every_status_type_and_claim_status() -> None:
    assert {s.route[-1].status for s in seed.RANDOM_BAGS} == set(BagStatus)
    claims = [s.claim for s in seed.RANDOM_BAGS if s.claim is not None]
    assert 8 <= len(claims) <= 12
    assert {c.type for c in claims} == set(ClaimType)
    final = {c.steps[-1].status if c.steps else ClaimStatus.ABIERTO for c in claims}
    assert final == set(ClaimStatus)
    overdue = [
        c
        for c in claims
        if c.created_hours_ago > 48
        and (c.steps[-1].status if c.steps else ClaimStatus.ABIERTO)
        in (ClaimStatus.ABIERTO, ClaimStatus.EN_REVISION)
    ]
    assert len(overdue) >= 2


def test_random_claims_respect_br_05_br_06_and_br_07() -> None:
    for spec in seed.RANDOM_BAGS:
        for previous, current in zip(spec.route, spec.route[1:], strict=False):
            assert bag_state.can_transition(previous.status, current.status)
            assert previous.hours_ago > current.hours_ago > 0
        if spec.claim is None:
            continue
        claim = spec.claim
        state = _status_at(spec, claim.created_hours_ago)
        assert claim.created_hours_ago > 0
        if claim.type is ClaimType.DANADA:
            assert state in {"llegado", "entregado"}
        else:
            assert state in {"retrasado", "extraviado"}
        times = [claim.created_hours_ago] + [s.hours_ago for s in claim.steps]
        assert times == sorted(times, reverse=True)
        assert all(t > 0 for t in times)
        for step in claim.steps:
            if step.status in (ClaimStatus.RESUELTO, ClaimStatus.RECHAZADO):
                assert step.comment  # BR-07


def test_seeded_bags_have_at_most_one_open_claim_each(db: Session, seeded) -> None:
    open_claims = list(
        db.scalars(
            select(Claim.bag_id).where(Claim.status.in_(["abierto", "en_revision"]))
        )
    )
    assert len(open_claims) == len(set(open_claims))


@pytest.mark.parametrize("code", RANDOM_CODES)
def test_random_passenger_has_a_matching_hash_mask_and_unique_flight_number(
    db: Session, seeded, code: str
) -> None:
    passenger = next(p for p in seed.RANDOM_PASSENGERS if p.ticket.code == code)
    ticket = db.scalar(select(Ticket).where(Ticket.ticket_code == code))
    assert ticket is not None
    assert ticket.flight.number == passenger.ticket.flight
    assert ticket.cedula_hash == hash_cedula(passenger.ticket.cedula)
    assert ticket.passport_masked == mask_cedula(
        normalize_cedula(passenger.ticket.cedula)
    )
    flights = list(
        db.scalars(select(Flight).where(Flight.number == passenger.ticket.flight))
    )
    assert len(flights) == 1


def test_random_bags_are_loaded_with_the_planned_counts(db: Session, seeded) -> None:
    assert seeded.bags == len(seed.BAGS)
    assert _count(db, Bag) == len(seed.BAGS) == 14 + len(seed.RANDOM_BAGS)
    assert _count(db, Claim) == sum(1 for s in seed.BAGS if s.claim)
