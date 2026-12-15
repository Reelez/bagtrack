"""RF-05: claim creation by ticket at service level (BR-04, BR-05, BR-06, BR-09).

The HTTP endpoint (`POST /tracking/claims`) arrives with the tracking API; here the
rules are exercised through `claim_service.create_claim`. CA-01, CA-02 and CA-10.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Claim, Notification
from app.models.enums import BagStatus, ClaimType
from app.schemas.claim import ClaimCreate
from app.services import claim_service
from app.services.claim_service import is_eligible_for_claim


def _create(db: Session, ticket, bag_id: int, type_: str = "retrasada") -> Claim:
    data = ClaimCreate(bag_id=bag_id, type=type_, description="The bag did not arrive.")
    return claim_service.create_claim(db, ticket, data)


def test_ca01_ticket_claims_delayed_bag_and_gets_one_notification(
    db: Session, make_ticket, make_bag
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status="retrasado")
    claim = _create(db, ticket, bag.id)
    assert claim.status == "abierto"
    assert claim.bag_id == bag.id
    assert claim.bag_tag_code == bag.tag_code
    assert claim.ticket_id == ticket.id
    assert claim.ticket_code == ticket.ticket_code
    assert claim.passenger_name == ticket.passenger_name
    assert claim.type == "retrasada"
    assert claim.resolution_note is None
    assert claim.resolved_at is None
    assert claim.is_overdue is False
    notifications = db.query(Notification).all()
    assert len(notifications) == 1
    assert notifications[0].ticket_id == ticket.id
    assert notifications[0].related_claim_id == claim.id
    assert notifications[0].related_bag_id == bag.id


def test_ca02_claim_on_registered_bag_is_rejected_with_422(
    db: Session, make_ticket, make_bag
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status="registrado")
    with pytest.raises(BusinessRuleError):
        _create(db, ticket, bag.id)
    assert db.query(Claim).count() == 0
    assert db.query(Notification).count() == 0


@pytest.mark.parametrize(
    ("bag_status", "claim_type", "allowed"),
    [
        ("retrasado", "retrasada", True),
        ("retrasado", "extraviada", True),
        ("extraviado", "extraviada", True),
        ("extraviado", "danada", True),
        ("llegado", "danada", True),
        ("entregado", "danada", True),
        ("llegado", "retrasada", False),
        ("entregado", "extraviada", False),
        ("registrado", "danada", False),
        ("en_transito", "retrasada", False),
        ("en_transito", "danada", False),
    ],
)
def test_br05_eligibility_matrix(
    db: Session, make_ticket, make_bag, bag_status: str, claim_type: str, allowed: bool
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status=bag_status)
    if allowed:
        assert _create(db, ticket, bag.id, claim_type).status == "abierto"
    else:
        with pytest.raises(BusinessRuleError):
            _create(db, ticket, bag.id, claim_type)


def test_ca10_second_open_claim_on_same_bag_returns_409(
    db: Session, make_ticket, make_bag
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status="extraviado")
    _create(db, ticket, bag.id)
    with pytest.raises(ConflictError):
        _create(db, ticket, bag.id, "extraviada")
    assert db.query(Claim).count() == 1
    assert db.query(Notification).count() == 1


def test_ca10_claim_in_review_also_blocks_a_new_claim(
    db: Session, make_ticket, make_bag
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status="retrasado")
    first = _create(db, ticket, bag.id)
    first.status = "en_revision"
    db.commit()
    with pytest.raises(ConflictError):
        _create(db, ticket, bag.id)


@pytest.mark.parametrize("final_status", ["resuelto", "rechazado"])
def test_br06_new_claim_allowed_after_previous_one_is_closed(
    db: Session, make_ticket, make_bag, final_status: str
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status="retrasado")
    first = _create(db, ticket, bag.id)
    first.status = final_status
    first.resolved_at = datetime.now(UTC)
    db.commit()
    assert _create(db, ticket, bag.id).status == "abierto"


def test_br04_claim_on_another_tickets_bag_is_not_found(
    db: Session, make_ticket, make_bag
) -> None:
    owner = make_ticket()
    other = make_ticket()
    bag = make_bag(owner, status="retrasado")
    with pytest.raises(NotFoundError):
        _create(db, other, bag.id)
    assert db.query(Claim).count() == 0


def test_claim_on_missing_bag_is_not_found(db: Session, make_ticket) -> None:
    with pytest.raises(NotFoundError):
        _create(db, make_ticket(), 9999)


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
def test_invalid_payload_is_rejected_by_the_schema(payload: dict) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ClaimCreate.model_validate(payload)


def test_description_at_limit_is_accepted_and_trimmed(
    db: Session, make_ticket, make_bag
) -> None:
    ticket = make_ticket()
    bag = make_bag(ticket, status="retrasado")
    data = ClaimCreate.model_validate(
        {
            "bag_id": bag.id,
            "type": "retrasada",
            "description": f"  {'x' * 1000}  ",
        }
    )
    claim = claim_service.create_claim(db, ticket, data)
    assert claim.description == "x" * 1000


def test_unit_is_eligible_for_claim_accepts_strings() -> None:
    assert is_eligible_for_claim("retrasado", ClaimType.RETRASADA)
    assert is_eligible_for_claim(BagStatus.LLEGADO, ClaimType.DANADA)
    assert not is_eligible_for_claim(BagStatus.LLEGADO, ClaimType.RETRASADA)


def test_ca10_concurrent_duplicate_is_caught_by_partial_unique_index(
    db: Session, monkeypatch: pytest.MonkeyPatch, make_ticket, make_bag
) -> None:
    from app.repositories import claim_repository

    ticket = make_ticket()
    bag = make_bag(ticket, status="retrasado")
    _create(db, ticket, bag.id)
    # Simulate the race: the pre-check misses the claim created by another request.
    monkeypatch.setattr(claim_repository, "get_open_for_bag", lambda *_a: None)
    with pytest.raises(ConflictError):
        _create(db, ticket, bag.id)
    assert db.query(Claim).count() == 1
    assert db.query(Notification).count() == 1
