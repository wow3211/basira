from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database import get_db
from app.models.user import User
from app.services import search_log

router = APIRouter(prefix="/api/admin/insights", tags=["admin-insights"])


@router.get("/searches")
def search_report(response: Response, days: int = 30, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    """Admin report: the most looked-up stocks, daily activity, US vs Saudi,
    searches that found nothing, and the most watchlisted stocks."""
    response.headers["Cache-Control"] = "no-store"
    return search_log.report(db, days=days if days in (7, 30, 90) else 30)
