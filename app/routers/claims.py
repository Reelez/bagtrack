from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.routers.dependencies import require_passenger
from app.routers.responses import CONFLICT, FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.schemas.claim import ClaimCreate, ClaimOut
from app.services import claim_service

router = APIRouter(prefix="/claims", tags=["claims"])


@router.post(
    "",
    response_model=ClaimOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        **UNAUTHORIZED,
        **FORBIDDEN,
        **NOT_FOUND,
        **CONFLICT,
        422: {"description": "Invalid data or bag not eligible (BR-05)"},
    },
)
def create_claim(
    data: ClaimCreate,
    claimant: User = Depends(require_passenger),
    db: Session = Depends(get_db),
) -> ClaimOut:
    """Create a claim on one of the caller's bags (passenger only)."""
    return ClaimOut.model_validate(claim_service.create_claim(db, claimant, data))
