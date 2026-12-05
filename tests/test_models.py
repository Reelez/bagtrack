"""Constraint tests for the data model (docs/specs/data-model.md)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Claim, Flight, Notification, User


def make_user(db: Session, email: str = "p@example.com", role: str = "passenger"):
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


def make_bag(db: Session, owner: User, flight: Flight, tag: str = "BT-000001") -> Bag:
    bag = Bag(tag_code=tag, owner_id=owner.id, flight_id=flight.id, description="Blue")
    db.add(bag)
    db.commit()
    return bag


@pytest.fixture
def setup(db: Session):
    owner = make_user(db)
    flight = make_flight(db)
    bag = make_bag(db, owner, flight)
    return owner, flight, bag


def assert_integrity_error(db: Session, obj) -> None:
    db.add(obj)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_defaults_are_applied(db: Session, setup) -> None:
    owner, _flight, bag = setup
    assert owner.created_at is not None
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
    owner, flight, _bag = setup
    assert_integrity_error(
        db, Bag(tag_code=tag, owner_id=owner.id, flight_id=flight.id, description="x")
    )


def test_bag_tag_code_is_unique(db: Session, setup) -> None:
    owner, flight, bag = setup
    assert_integrity_error(
        db,
        Bag(
            tag_code=bag.tag_code,
            owner_id=owner.id,
            flight_id=flight.id,
            description="Other",
        ),
    )


def test_bag_status_and_weight_are_checked(db: Session, setup) -> None:
    owner, flight, _bag = setup
    assert_integrity_error(
        db,
        Bag(
            tag_code="BT-000002",
            owner_id=owner.id,
            flight_id=flight.id,
            description="x",
            status="lost",
        ),
    )
    assert_integrity_error(
        db,
        Bag(
            tag_code="BT-000003",
            owner_id=owner.id,
            flight_id=flight.id,
            description="x",
            weight_kg=Decimal("0"),
        ),
    )


def test_bag_requires_existing_owner(db: Session, setup) -> None:
    _owner, flight, _bag = setup
    assert_integrity_error(
        db,
        Bag(tag_code="BT-000009", owner_id=999, flight_id=flight.id, description="x"),
    )


def test_user_with_bags_cannot_be_deleted(db: Session, setup) -> None:
    owner, _flight, _bag = setup
    db.delete(owner)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_bag_event_status_is_checked(db: Session, setup) -> None:
    owner, _flight, bag = setup
    db.add(
        BagEvent(
            bag_id=bag.id, status="en_transito", location="PTY", created_by=owner.id
        )
    )
    db.commit()
    assert_integrity_error(
        db, BagEvent(bag_id=bag.id, status="nope", location="PTY", created_by=owner.id)
    )
    assert_integrity_error(
        db,
        BagEvent(bag_id=bag.id, status="llegado", location=" ", created_by=owner.id),
    )


def make_claim(bag: Bag, **overrides) -> Claim:
    values = {
        "bag_id": bag.id,
        "claimant_id": bag.owner_id,
        "type": "retrasada",
        "description": "Late",
    }
    values.update(overrides)
    return Claim(**values)


def test_claim_defaults_to_open(db: Session, setup) -> None:
    _owner, _flight, bag = setup
    claim = make_claim(bag)
    db.add(claim)
    db.commit()
    assert claim.status == "abierto"
    assert claim.resolved_at is None


def test_claim_type_and_status_are_checked(db: Session, setup) -> None:
    _owner, _flight, bag = setup
    assert_integrity_error(db, make_claim(bag, type="dañada"))
    assert_integrity_error(db, make_claim(bag, status="cerrado"))


def test_second_open_claim_for_same_bag_is_rejected(db: Session, setup) -> None:
    """BR-06: only one claim in abierto or en_revision per bag."""
    _owner, _flight, bag = setup
    db.add(make_claim(bag))
    db.commit()
    assert_integrity_error(db, make_claim(bag, type="extraviada"))
    assert_integrity_error(db, make_claim(bag, status="en_revision"))


def test_new_claim_allowed_after_previous_is_closed(db: Session, setup) -> None:
    _owner, _flight, bag = setup
    first = make_claim(bag)
    db.add(first)
    db.commit()
    first.status = "resuelto"
    first.resolved_at = datetime(2026, 12, 11, tzinfo=UTC)
    db.commit()
    db.add(make_claim(bag, type="danada"))
    db.commit()


def test_resolved_at_must_match_status(db: Session, setup) -> None:
    _owner, _flight, bag = setup
    assert_integrity_error(db, make_claim(bag, status="resuelto"))
    assert_integrity_error(
        db, make_claim(bag, resolved_at=datetime(2026, 12, 11, tzinfo=UTC))
    )


def test_notification_requires_related_entity(db: Session, setup) -> None:
    owner, _flight, bag = setup
    assert_integrity_error(db, Notification(user_id=owner.id, subject="s", body="b"))
    db.add(Notification(user_id=owner.id, subject="s", body="b", related_bag_id=bag.id))
    db.commit()
