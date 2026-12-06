"""Constraint tests for the data model (docs/specs/data-model.md)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Claim, Flight, Notification, Ticket, User


def make_user(db: Session, email: str = "p@example.com", role: str = "agent"):
    user = User(name="Pat", email=email, password_hash="x", role=role)
    db.add(user)
    db.commit()
    return user


def make_flight(db: Session, number: str = "CM123") -> Flight:
    flight = Flight(
        number=number,
        origin="PTY",
        destination="MIA",
        departure_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
    )
    db.add(flight)
    db.commit()
    return flight


HASH = "a" * 64


def make_ticket(db: Session, flight: Flight, code: str = "Q4K7MZ", **extra) -> Ticket:
    values = {
        "ticket_code": code,
        "passenger_name": "Ana Perez",
        "cedula_hash": HASH,
        "flight_id": flight.id,
    }
    values.update(extra)
    ticket = Ticket(**values)
    db.add(ticket)
    db.commit()
    return ticket


def make_bag(db: Session, ticket: Ticket, tag: str = "BT-000001") -> Bag:
    bag = Bag(tag_code=tag, ticket_id=ticket.id, description="Blue")
    db.add(bag)
    db.commit()
    return bag


@pytest.fixture
def setup(db: Session):
    staff = make_user(db)
    flight = make_flight(db)
    ticket = make_ticket(db, flight)
    bag = make_bag(db, ticket)
    return staff, ticket, bag


def assert_integrity_error(db: Session, obj) -> None:
    db.add(obj)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_defaults_are_applied(db: Session, setup) -> None:
    staff, ticket, bag = setup
    assert staff.created_at is not None
    assert ticket.created_at is not None
    assert ticket.email is None
    db.refresh(bag)
    assert bag.status == "registrado"
    assert bag.created_at is not None
    assert bag.weight_kg is None


def test_user_email_is_unique(db: Session) -> None:
    make_user(db, "dup@example.com")
    assert_integrity_error(
        db, User(name="B", email="dup@example.com", password_hash="x", role="agent")
    )


def test_user_role_is_checked(db: Session) -> None:
    assert_integrity_error(
        db, User(name="B", email="b@example.com", password_hash="x", role="admin")
    )


def test_user_name_cannot_be_blank(db: Session) -> None:
    assert_integrity_error(
        db, User(name="  ", email="b@example.com", password_hash="x", role="agent")
    )


def test_flight_iata_codes_must_have_three_letters(db: Session) -> None:
    assert_integrity_error(
        db,
        Flight(
            number="CM1",
            origin="PT",
            destination="MIA",
            departure_at=datetime(2026, 12, 10, tzinfo=UTC),
        ),
    )


def test_flight_number_and_departure_are_unique(db: Session) -> None:
    flight = make_flight(db)
    assert_integrity_error(
        db,
        Flight(
            number=flight.number,
            origin="PTY",
            destination="BOG",
            departure_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
        ),
    )


@pytest.mark.parametrize("tag", ["XX-000001", "BT-12345", "BT-1234567", "bt-000001"])
def test_bag_tag_code_format_is_checked(db: Session, setup, tag: str) -> None:
    _staff, ticket, _bag = setup
    assert_integrity_error(db, Bag(tag_code=tag, ticket_id=ticket.id, description="x"))


def test_bag_tag_code_is_unique(db: Session, setup) -> None:
    _staff, ticket, bag = setup
    assert_integrity_error(
        db, Bag(tag_code=bag.tag_code, ticket_id=ticket.id, description="Other")
    )


def test_bag_status_and_weight_are_checked(db: Session, setup) -> None:
    _staff, ticket, _bag = setup
    assert_integrity_error(
        db,
        Bag(tag_code="BT-000002", ticket_id=ticket.id, description="x", status="lost"),
    )
    assert_integrity_error(
        db,
        Bag(
            tag_code="BT-000003",
            ticket_id=ticket.id,
            description="x",
            weight_kg=Decimal("0"),
        ),
    )


def test_bag_requires_existing_ticket(db: Session, setup) -> None:
    assert_integrity_error(
        db, Bag(tag_code="BT-000009", ticket_id=999, description="x")
    )


def test_bag_has_no_flight_column_and_takes_the_flight_of_its_ticket(
    db: Session, setup
) -> None:
    _staff, ticket, bag = setup
    assert "flight_id" not in Bag.__table__.columns
    assert "owner_id" not in Bag.__table__.columns
    assert bag.flight.id == ticket.flight_id
    assert bag.ticket_code == ticket.ticket_code
    assert bag.passenger_name == ticket.passenger_name


def test_ticket_with_bags_cannot_be_deleted(db: Session, setup) -> None:
    _staff, ticket, _bag = setup
    db.delete(ticket)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_flight_with_tickets_cannot_be_deleted(db: Session, setup) -> None:
    _staff, ticket, _bag = setup
    db.delete(ticket.flight)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_ticket_code_is_unique_and_six_characters(db: Session, setup) -> None:
    _staff, ticket, _bag = setup
    assert_integrity_error(
        db,
        Ticket(
            ticket_code=ticket.ticket_code,
            passenger_name="Other",
            cedula_hash=HASH,
            flight_id=ticket.flight_id,
        ),
    )
    for code in ("Q4K7M", "Q4K7MZZ"):
        assert_integrity_error(
            db,
            Ticket(
                ticket_code=code,
                passenger_name="Other",
                cedula_hash=HASH,
                flight_id=ticket.flight_id,
            ),
        )


def test_ticket_checks_name_hash_length_and_flight(db: Session, setup) -> None:
    _staff, ticket, _bag = setup
    base = {"cedula_hash": HASH, "flight_id": ticket.flight_id}
    assert_integrity_error(
        db, Ticket(ticket_code="AAAAAA", passenger_name="  ", **base)
    )
    assert_integrity_error(
        db,
        Ticket(
            ticket_code="AAAAAB",
            passenger_name="X",
            cedula_hash="short",
            flight_id=ticket.flight_id,
        ),
    )
    assert_integrity_error(
        db,
        Ticket(
            ticket_code="AAAAAC",
            passenger_name="X",
            cedula_hash=HASH,
            flight_id=999,
        ),
    )


def test_several_tickets_may_share_a_cedula_hash(db: Session, setup) -> None:
    _staff, ticket, _bag = setup
    other = make_ticket(
        db, ticket.flight, code="AAAAAA", cedula_hash=ticket.cedula_hash
    )
    assert other.cedula_hash == ticket.cedula_hash


def test_bag_event_status_is_checked(db: Session, setup) -> None:
    staff, _ticket, bag = setup
    db.add(
        BagEvent(
            bag_id=bag.id, status="en_transito", location="PTY", created_by=staff.id
        )
    )
    db.commit()
    assert_integrity_error(
        db, BagEvent(bag_id=bag.id, status="nope", location="PTY", created_by=staff.id)
    )
    assert_integrity_error(
        db,
        BagEvent(bag_id=bag.id, status="llegado", location=" ", created_by=staff.id),
    )


def make_claim(bag: Bag, **overrides) -> Claim:
    values = {
        "bag_id": bag.id,
        "ticket_id": bag.ticket_id,
        "type": "retrasada",
        "description": "Late",
    }
    values.update(overrides)
    return Claim(**values)


def test_claim_defaults_to_open(db: Session, setup) -> None:
    _staff, _ticket, bag = setup
    claim = make_claim(bag)
    db.add(claim)
    db.commit()
    assert claim.status == "abierto"
    assert claim.resolved_at is None


def test_claim_type_and_status_are_checked(db: Session, setup) -> None:
    _staff, _ticket, bag = setup
    assert_integrity_error(db, make_claim(bag, type="dañada"))
    assert_integrity_error(db, make_claim(bag, status="cerrado"))


def test_second_open_claim_for_same_bag_is_rejected(db: Session, setup) -> None:
    """BR-06: only one claim in abierto or en_revision per bag."""
    _staff, _ticket, bag = setup
    db.add(make_claim(bag))
    db.commit()
    assert_integrity_error(db, make_claim(bag, type="extraviada"))
    assert_integrity_error(db, make_claim(bag, status="en_revision"))


def test_new_claim_allowed_after_previous_is_closed(db: Session, setup) -> None:
    _staff, _ticket, bag = setup
    first = make_claim(bag)
    db.add(first)
    db.commit()
    first.status = "resuelto"
    first.resolved_at = datetime(2026, 12, 11, tzinfo=UTC)
    db.commit()
    db.add(make_claim(bag, type="danada"))
    db.commit()


def test_resolved_at_must_match_status(db: Session, setup) -> None:
    _staff, _ticket, bag = setup
    assert_integrity_error(db, make_claim(bag, status="resuelto"))
    assert_integrity_error(
        db, make_claim(bag, resolved_at=datetime(2026, 12, 11, tzinfo=UTC))
    )


def test_notification_requires_related_entity(db: Session, setup) -> None:
    _staff, ticket, bag = setup
    assert_integrity_error(db, Notification(ticket_id=ticket.id, subject="s", body="b"))
    db.add(
        Notification(ticket_id=ticket.id, subject="s", body="b", related_bag_id=bag.id)
    )
    db.commit()


def test_notification_exposes_ticket_code_and_recipient_email(
    db: Session, setup
) -> None:
    _staff, ticket, bag = setup
    ticket.email = "ana@example.com"
    note = Notification(
        ticket_id=ticket.id, subject="s", body="b", related_bag_id=bag.id
    )
    db.add(note)
    db.commit()
    assert note.ticket_code == ticket.ticket_code
    assert note.recipient_email == "ana@example.com"
