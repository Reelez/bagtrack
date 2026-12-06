from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.models.enums import ClaimStatus, ClaimType
from app.routers.dependencies import require_staff
from app.routers.responses import CONFLICT, NOT_FOUND, UNAUTHORIZED
from app.schemas.claim import ClaimOut, ClaimStatusUpdate
from app.services import claim_service

router = APIRouter(prefix="/claims", tags=["claims"])


@router.get("", response_model=list[ClaimOut], responses={**UNAUTHORIZED})
def list_claims(
    status_filter: ClaimStatus | None = Query(default=None, alias="status"),
    type_filter: ClaimType | None = Query(default=None, alias="type"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[ClaimOut]:
    """List claims (agent or supervisor).

    Optional `status` and `type` filters combine with AND.
    """
    claims = claim_service.list_claims(
        db,
        status=status_filter,
        claim_type=type_filter,
        limit=limit,
        offset=offset,
    )
    return [ClaimOut.model_validate(claim) for claim in claims]


@router.get(
    "/{claim_id}",
    response_model=ClaimOut,
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def get_claim(
    claim_id: int,
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> ClaimOut:
    """Claim detail (agent or supervisor)."""
    return ClaimOut.model_validate(claim_service.get_claim(db, claim_id))


@router.patch(
    "/{claim_id}/status",
    response_model=ClaimOut,
    responses={
        **UNAUTHORIZED,
        **NOT_FOUND,
        **CONFLICT,
        422: {"description": "Invalid data or missing comment (BR-07)"},
    },
)
def change_claim_status(
    claim_id: int,
    data: ClaimStatusUpdate,
    actor: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> ClaimOut:
    """Change a claim status (agent or supervisor), notifying the ticket."""
    return ClaimOut.model_validate(
        claim_service.change_status(db, actor, claim_id, data)
    )
