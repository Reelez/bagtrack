from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.routers.dependencies import require_staff
from app.routers.responses import CONFLICT, FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.schemas.bag import BagCreate, BagEventCreate, BagEventOut, BagOut
from app.services import bag_service

router = APIRouter(prefix="/bags", tags=["bags"])


@router.post(
    "",
    response_model=BagOut,
    status_code=status.HTTP_201_CREATED,
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND, **CONFLICT},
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
    responses={**UNAUTHORIZED, **FORBIDDEN, **NOT_FOUND, **CONFLICT},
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
