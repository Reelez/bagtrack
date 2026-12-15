"""Claims: creation, queries and status changes (RF-05 to RF-08; BR-04 to BR-10)."""

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Bag, Claim, Ticket, User
from app.models.enums import BagStatus, ClaimStatus, ClaimType
from app.repositories import claim_repository
from app.schemas.claim import ClaimCreate, ClaimStatusUpdate
from app.services import bag_service, claim_state, notification_service

_OPEN_CLAIM_EXISTS = "The bag already has an open claim"

_ALWAYS_ELIGIBLE = frozenset({BagStatus.RETRASADO, BagStatus.EXTRAVIADO})
_DAMAGE_ELIGIBLE = frozenset({BagStatus.LLEGADO, BagStatus.ENTREGADO})


def is_eligible_for_claim(bag_status: BagStatus | str, claim_type: ClaimType) -> bool:
    """BR-05: bag `retrasado`/`extraviado`, or damage on `llegado`/`entregado`."""
    current = BagStatus(bag_status)
    if current in _ALWAYS_ELIGIBLE:
        return True
    return claim_type == ClaimType.DANADA and current in _DAMAGE_ELIGIBLE


def create_claim(db: Session, ticket: Ticket, data: ClaimCreate) -> Claim:
    """Create an `abierto` claim on a bag of the ticket and notify it (BR-09).

    Check order follows api.md: 404 (missing or of another ticket, BR-04), 422
    (BR-05), 409 (BR-06). The claim and its notification are committed together.
    """
    bag: Bag = bag_service.get_ticket_bag(db, ticket.id, data.bag_id)
    if not is_eligible_for_claim(bag.status, data.type):
        raise BusinessRuleError(
            f"A '{data.type.value}' claim is not allowed "
            f"while the bag is '{bag.status}'"
        )
    if claim_repository.get_open_for_bag(db, bag.id) is not None:
        raise ConflictError(_OPEN_CLAIM_EXISTS)

    try:
        claim = claim_repository.add(
            db,
            Claim(
                bag_id=bag.id,
                ticket_id=ticket.id,
                type=data.type.value,
                description=data.description,
                status=ClaimStatus.ABIERTO.value,
            ),
        )
        notification = notification_service.notify_claim_created(db, claim, bag)
        db.commit()
    except IntegrityError as exc:  # concurrent request hit the BR-06 partial index
        db.rollback()
        raise ConflictError(_OPEN_CLAIM_EXISTS) from exc
    notification_service.deliver(db, notification)
    db.refresh(claim)
    return claim


def list_claims(
    db: Session,
    *,
    status: ClaimStatus | None = None,
    claim_type: ClaimType | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Claim]:
    """List every claim for the staff (RF-07); `status` and `claim_type` use AND."""
    return claim_repository.list_claims(
        db,
        status=status.value if status else None,
        claim_type=claim_type.value if claim_type else None,
        limit=limit,
        offset=offset,
    )


def get_claim(db: Session, claim_id: int) -> Claim:
    """Return a claim or raise 404 when it does not exist."""
    claim = claim_repository.get_by_id(db, claim_id)
    if claim is None:
        raise NotFoundError("Claim not found")
    return claim


def change_status(
    db: Session, actor: User, claim_id: int, data: ClaimStatusUpdate
) -> Claim:
    """Apply an ADR-0006 transition, record the comment and notify (BR-07, BR-09).

    Check order follows api.md: 404, 422 (missing comment), 409 (transition). The
    change and its notification are committed in one transaction (CA-07).
    """
    claim = claim_repository.get_for_update(db, claim_id)
    if claim is None:
        raise NotFoundError("Claim not found")
    comment = data.comment.strip() if data.comment else ""
    if claim_state.requires_comment(data.status) and not comment:
        raise BusinessRuleError(
            f"A comment is required to set the claim to '{data.status.value}'"
        )
    if not claim_state.can_transition(claim.status, data.status):
        raise ConflictError(
            f"Transition from '{claim.status}' to '{data.status.value}' is not allowed"
        )
    claim.status = data.status.value
    if comment:
        claim.resolution_note = comment
    if claim_state.requires_comment(data.status):
        claim.resolved_at = datetime.now(UTC)
    notification = notification_service.notify_claim_status_changed(
        db, claim, claim.bag
    )
    db.commit()
    notification_service.deliver(db, notification)
    db.refresh(claim)
    return claim
