"""Public ticket tracking: lookup, tracked bags and claims (RF-04 to RF-06).

BR-04: every query is scoped to the ticket of the token; a resource of another
ticket is as missing as a nonexistent one. BR-11: the ID document is checked with
an HMAC compared in constant time, and an unknown ticket and a wrong document get
the same answer. BR-12: failures feed the limiter, which also refuses lookups while
a key is locked. Neither the ID document nor its hash is ever logged or returned.
"""

import hmac
import logging

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, RateLimitedError
from app.core.security import create_ticket_token
from app.core.tickets import flight_date_window, hash_cedula
from app.models import Bag, BagEvent, Claim, Ticket
from app.repositories import bag_repository, claim_repository, ticket_repository
from app.schemas.claim import ClaimCreate
from app.schemas.ticket import FlightOut
from app.schemas.tracking import (
    FlightLookupRequest,
    LookupOut,
    LookupRequest,
    TicketSummaryOut,
    TrackedBagDetailOut,
    TrackedBagOut,
    TrackedClaimOut,
    TrackedEventOut,
)
from app.services import bag_service, claim_service
from app.services.lookup_limiter import (
    FLIGHT_NAMESPACE,
    LookupBlocked,
    LookupLimiter,
)

logger = logging.getLogger(__name__)

LOOKUP_NOT_FOUND = (
    "No encontramos una compra con ese ID de compra y ese número de pasaporte."
)
# Compared against when the ticket does not exist, so both paths do the same work.
_DUMMY_HASH = "0" * 64


def mask_ticket_code(ticket_code: str) -> str:
    """Keep only the first two characters for logs (ADR-0009)."""
    return f"{ticket_code[:2]}****"


def _lockout_message(retry_after: int) -> str:
    minutes = max(1, -(-retry_after // 60))
    return (
        "Demasiados intentos fallidos. "
        f"Vuelve a intentarlo en {minutes} minuto{'s' if minutes != 1 else ''}."
    )


def lookup(
    db: Session, limiter: LookupLimiter, client_ip: str, data: LookupRequest
) -> LookupOut:
    """Verify ticket code and ID document and issue a ticket token (BR-11, BR-12)."""
    # Check and count in one atomic step: a failure slot is reserved before the ID
    # document is verified, so concurrent requests cannot all slip past the limit.
    try:
        reservation = limiter.acquire(client_ip, data.ticket_code)
    except LookupBlocked as blocked:
        logger.warning(
            "Lookup refused (locked) ip=%s ticket=%s",
            client_ip,
            mask_ticket_code(data.ticket_code),
        )
        raise RateLimitedError(
            _lockout_message(blocked.retry_after), blocked.retry_after
        ) from None

    ticket = ticket_repository.get_by_code(db, data.ticket_code)
    stored_hash = ticket.cedula_hash if ticket is not None else _DUMMY_HASH
    # Always hash and always compare, whether or not the ticket exists.
    matches = hmac.compare_digest(hash_cedula(data.cedula), stored_hash)
    if ticket is None or not matches:
        logger.warning(
            "Lookup failed ip=%s ticket=%s",
            client_ip,
            mask_ticket_code(data.ticket_code),
        )
        raise NotFoundError(LOOKUP_NOT_FOUND)

    limiter.release_success(reservation)
    return _issue_lookup(db, ticket)


def _issue_lookup(db: Session, ticket: Ticket) -> LookupOut:
    settings = get_settings()
    return LookupOut(
        access_token=create_ticket_token(ticket.id),
        expires_in=settings.ticket_token_expire_minutes * 60,
        ticket=ticket_summary(ticket),
        bags=list_bags(db, ticket),
    )


def lookup_by_flight(
    db: Session, limiter: LookupLimiter, client_ip: str, data: FlightLookupRequest
) -> LookupOut:
    """Verify flight number, date and ID document; issue a ticket token (ADR-0010).

    Same guarantees as `lookup`: BR-11 uniform 404 and BR-12 failure counting, here
    per client and per flight key (number and date). The input is never logged: a
    failure records only the client. The ID document hash is always computed and
    always compared, whether or not a ticket was found. The 404 body is the one of
    `lookup` (the web page shows its own message for this flow).
    """
    flight_key = f"{data.flight_number}|{data.flight_date.isoformat()}"
    try:
        reservation = limiter.acquire(client_ip, flight_key, namespace=FLIGHT_NAMESPACE)
    except LookupBlocked as blocked:
        logger.warning("Flight lookup refused (locked) ip=%s", client_ip)
        raise RateLimitedError(
            _lockout_message(blocked.retry_after), blocked.retry_after
        ) from None

    computed = hash_cedula(data.cedula)
    start, end = flight_date_window(data.flight_date)
    ticket = ticket_repository.find_by_flight_and_hash(
        db, data.flight_number, start, end, computed
    )
    stored_hash = ticket.cedula_hash if ticket is not None else _DUMMY_HASH
    matches = hmac.compare_digest(computed, stored_hash)
    if ticket is None or not matches:
        logger.warning("Flight lookup failed ip=%s", client_ip)
        raise NotFoundError(LOOKUP_NOT_FOUND)

    limiter.release_success(reservation)
    return _issue_lookup(db, ticket)


def ticket_summary(ticket: Ticket) -> TicketSummaryOut:
    return TicketSummaryOut(
        ticket_code=ticket.ticket_code,
        passenger_name=ticket.passenger_name,
        flight=FlightOut.model_validate(ticket.flight),
        email_notifications=bool(ticket.email),
    )


def _tracked_bag(
    bag: Bag, events: list[BagEvent], open_claim_id: int | None
) -> TrackedBagOut:
    last = events[-1] if events else None
    return TrackedBagOut(
        id=bag.id,
        tag_code=bag.tag_code,
        description=bag.description,
        weight_kg=float(bag.weight_kg) if bag.weight_kg is not None else None,
        status=bag.status,
        current_location=last.location if last is not None else None,
        last_update_at=last.created_at if last is not None else bag.created_at,
        open_claim_id=open_claim_id,
    )


def list_bags(db: Session, ticket: Ticket) -> list[TrackedBagOut]:
    """Bags of the ticket with status, current location and open claim."""
    bags = bag_repository.list_for_ticket(db, ticket.id)
    ids = [bag.id for bag in bags]
    history = bag_repository.list_events_for_bags(db, ids)
    open_claims = claim_repository.open_claim_ids_for_bags(db, ids)
    return [_tracked_bag(bag, history[bag.id], open_claims.get(bag.id)) for bag in bags]


def get_bag_detail(db: Session, ticket: Ticket, bag_id: int) -> TrackedBagDetailOut:
    """A bag of the ticket with its route; 404 for a foreign or missing bag."""
    bag = bag_service.get_ticket_bag(db, ticket.id, bag_id)
    events = bag_repository.list_events(db, bag.id)
    open_claim = claim_repository.get_open_for_bag(db, bag.id)
    base = _tracked_bag(bag, events, open_claim.id if open_claim else None)
    return TrackedBagDetailOut(
        **base.model_dump(),
        flight=FlightOut.model_validate(ticket.flight),
        events=[TrackedEventOut.model_validate(event) for event in events],
    )


def create_claim(db: Session, ticket: Ticket, data: ClaimCreate) -> TrackedClaimOut:
    """Create a claim on a bag of the ticket (BR-04, BR-05, BR-06, BR-09)."""
    claim = claim_service.create_claim(db, ticket, data)
    return TrackedClaimOut.model_validate(claim)


def list_claims(db: Session, ticket: Ticket) -> list[TrackedClaimOut]:
    claims = claim_repository.list_for_ticket(db, ticket.id)
    return [TrackedClaimOut.model_validate(claim) for claim in claims]


def get_claim(db: Session, ticket: Ticket, claim_id: int) -> TrackedClaimOut:
    """A claim of the ticket; a foreign or missing claim is a 404 (BR-04, CA-15)."""
    claim: Claim | None = claim_repository.get_by_id(db, claim_id)
    if claim is None or claim.ticket_id != ticket.id:
        raise NotFoundError("Claim not found")
    return TrackedClaimOut.model_validate(claim)
