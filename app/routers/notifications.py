from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.routers.dependencies import get_current_user
from app.routers.responses import UNAUTHORIZED
from app.schemas.notification import NotificationOut
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut], responses={**UNAUTHORIZED})
def list_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    """Notifications of the authenticated user, newest first."""
    notifications = notification_service.list_for_user(
        db, user, limit=limit, offset=offset
    )
    return [NotificationOut.model_validate(item) for item in notifications]
