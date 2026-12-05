from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.routers.dependencies import require_staff
from app.routers.responses import CONFLICT, FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.schemas.bag import BagCreate, BagOut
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
