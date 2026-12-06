from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.models.enums import BagStatus
from app.routers.dependencies import require_staff
from app.routers.responses import CONFLICT, NOT_FOUND, UNAUTHORIZED
from app.schemas.bag import BagCreate, BagEventCreate, BagEventOut, BagOut
from app.schemas.ticket import TicketCodeInput
from app.services import bag_service

router = APIRouter(prefix="/bags", tags=["bags"])


@router.post(
    "",
    response_model=BagOut,
    status_code=status.HTTP_201_CREATED,
    responses={**UNAUTHORIZED, **NOT_FOUND, **CONFLICT},
)
def register_bag(
    data: BagCreate,
    actor: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> BagOut:
    """Register a bag (agent or supervisor)."""
    return BagOut.model_validate(bag_service.register_bag(db, actor, data))


@router.post(
    "/{bag_id}/events",
    response_model=BagEventOut,
    status_code=status.HTTP_201_CREATED,
    responses={**UNAUTHORIZED, **NOT_FOUND, **CONFLICT},
)
def change_bag_status(
    bag_id: int,
    data: BagEventCreate,
    actor: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> BagEventOut:
    """Change a bag status (agent or supervisor), recording history and notifying."""
    return BagEventOut.model_validate(
        bag_service.change_status(db, actor, bag_id, data)
    )


@router.get("", response_model=list[BagOut], responses={**UNAUTHORIZED})
def list_bags(
    status_filter: BagStatus | None = Query(default=None, alias="status"),
    tag_code: str | None = Query(default=None, max_length=9),
    ticket_code: TicketCodeInput | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[BagOut]:
    """List bags (agent or supervisor) with optional filters."""
    bags = bag_service.list_bags(
        db,
        status=status_filter,
        tag_code=tag_code,
        ticket_code=ticket_code,
        limit=limit,
        offset=offset,
    )
    return [BagOut.model_validate(bag) for bag in bags]


@router.get("/{bag_id}", response_model=BagOut, responses={**UNAUTHORIZED, **NOT_FOUND})
def get_bag(
    bag_id: int,
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> BagOut:
    """Bag detail (agent or supervisor)."""
    return BagOut.model_validate(bag_service.get_bag(db, bag_id))


@router.get(
    "/{bag_id}/events",
    response_model=list[BagEventOut],
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def list_bag_events(
    bag_id: int,
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[BagEventOut]:
    """Status history in chronological order."""
    events = bag_service.list_bag_events(db, bag_id)
    return [BagEventOut.model_validate(event) for event in events]
