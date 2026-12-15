"""Public ticket tracking (ADR-0009): lookup by ticket code and ID document.

`POST /tracking/lookup` is public. Every other route needs the ticket token it
returns (`typ = ticket`); staff tokens get 401 there, and ticket tokens get 401 on
the staff endpoints.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import DomainError
from app.models import Ticket
from app.routers.dependencies import get_current_ticket
from app.routers.responses import CONFLICT, NOT_FOUND, RATE_LIMITED, UNAUTHORIZED
from app.schemas.claim import ClaimCreate
from app.schemas.tracking import (
    FlightLookupRequest,
    LookupOut,
    LookupRequest,
    TicketSummaryOut,
    TrackedBagDetailOut,
    TrackedBagOut,
    TrackedClaimOut,
)
from app.services import tracking_service
from app.services.lookup_limiter import LookupLimiter, client_key, get_lookup_limiter

router = APIRouter(prefix="/tracking", tags=["tracking"])


@router.post(
    "/lookup",
    response_model=LookupOut,
    responses={
        **NOT_FOUND,
        **RATE_LIMITED,
        400: {"description": "Request without a client address"},
    },
)
def lookup(
    data: LookupRequest,
    request: Request,
    db: Session = Depends(get_db),
    limiter: LookupLimiter = Depends(get_lookup_limiter),
) -> LookupOut:
    """Check ticket code and ID document and return a ticket token with the bags.

    Public. An unknown code and a wrong document get the same 404; repeated failures
    lock the client or the code (429 with `Retry-After`). Clients are counted by IPv4
    address or IPv6 /64 prefix; a request with no client address is refused (400)
    rather than sharing a bucket with every other such request.
    """
    if request.client is None:
        raise DomainError("No se pudo identificar el origen de la solicitud.")
    return tracking_service.lookup(db, limiter, client_key(request.client.host), data)


@router.post(
    "/lookup-by-flight",
    response_model=LookupOut,
    responses={
        **NOT_FOUND,
        **RATE_LIMITED,
        400: {"description": "Request without a client address"},
    },
)
def lookup_by_flight(
    data: FlightLookupRequest,
    request: Request,
    db: Session = Depends(get_db),
    limiter: LookupLimiter = Depends(get_lookup_limiter),
) -> LookupOut:
    """Check flight number, passport and departure date; return a ticket token.

    Public. Alternative to `/lookup` for a passenger who does not have the purchase
    ID (ADR-0010). The date is the departure day in Panama time (UTC-5). Wrong
    passport, unknown flight and wrong date get the same 404; failures are counted
    per client and per flight and date (429 with `Retry-After`). Same response and
    token as `/lookup`.
    """
    if request.client is None:
        raise DomainError("No se pudo identificar el origen de la solicitud.")
    return tracking_service.lookup_by_flight(
        db, limiter, client_key(request.client.host), data
    )


@router.get("/ticket", response_model=TicketSummaryOut, responses={**UNAUTHORIZED})
def get_ticket(ticket: Ticket = Depends(get_current_ticket)) -> TicketSummaryOut:
    """Summary of the verified ticket (used to reload the page)."""
    return tracking_service.ticket_summary(ticket)


@router.get("/bags", response_model=list[TrackedBagOut], responses={**UNAUTHORIZED})
def list_bags(
    ticket: Ticket = Depends(get_current_ticket), db: Session = Depends(get_db)
) -> list[TrackedBagOut]:
    """Bags of the ticket with status and current location."""
    return tracking_service.list_bags(db, ticket)


@router.get(
    "/bags/{bag_id}",
    response_model=TrackedBagDetailOut,
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def get_bag(
    bag_id: int,
    ticket: Ticket = Depends(get_current_ticket),
    db: Session = Depends(get_db),
) -> TrackedBagDetailOut:
    """A bag of the ticket with its route; 404 for a bag of another ticket."""
    return tracking_service.get_bag_detail(db, ticket, bag_id)


@router.post(
    "/claims",
    response_model=TrackedClaimOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        **UNAUTHORIZED,
        **NOT_FOUND,
        **CONFLICT,
        422: {"description": "Invalid data or bag not eligible (BR-05)"},
    },
)
def create_claim(
    data: ClaimCreate,
    ticket: Ticket = Depends(get_current_ticket),
    db: Session = Depends(get_db),
) -> TrackedClaimOut:
    """Create a claim on a bag of the verified ticket and notify it."""
    return tracking_service.create_claim(db, ticket, data)


@router.get("/claims", response_model=list[TrackedClaimOut], responses={**UNAUTHORIZED})
def list_claims(
    ticket: Ticket = Depends(get_current_ticket), db: Session = Depends(get_db)
) -> list[TrackedClaimOut]:
    """Claims of the ticket, newest first."""
    return tracking_service.list_claims(db, ticket)


@router.get(
    "/claims/{claim_id}",
    response_model=TrackedClaimOut,
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def get_claim(
    claim_id: int,
    ticket: Ticket = Depends(get_current_ticket),
    db: Session = Depends(get_db),
) -> TrackedClaimOut:
    """A claim of the ticket; 404 for a claim of another ticket."""
    return tracking_service.get_claim(db, ticket, claim_id)
