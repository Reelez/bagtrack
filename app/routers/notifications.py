from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.routers.dependencies import require_staff
from app.routers.responses import UNAUTHORIZED
from app.schemas.notification import NotificationOut
from app.schemas.ticket import TicketCodeInput
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut], responses={**UNAUTHORIZED})
def list_notifications(
    ticket_code: TicketCodeInput | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    """Outbox of all notifications (agent or supervisor), newest first."""
    notifications = notification_service.list_notifications(
        db, ticket_code=ticket_code, limit=limit, offset=offset
    )
    return [NotificationOut.model_validate(item) for item in notifications]
