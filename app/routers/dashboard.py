from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.routers.dependencies import require_supervisor
from app.routers.responses import FORBIDDEN, UNAUTHORIZED
from app.schemas.dashboard import DashboardOut
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut, responses={**UNAUTHORIZED, **FORBIDDEN})
def get_dashboard(
    _supervisor: User = Depends(require_supervisor),
    db: Session = Depends(get_db),
) -> DashboardOut:
    """Totals by status, open claims and overdue claims (supervisor only)."""
    return dashboard_service.get_dashboard(db)
