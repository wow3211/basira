from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database import get_db
from app.models.user import User
from app.services import advisor

router = APIRouter(prefix="/api/advisor", tags=["advisor (experimental)"])


@router.get("/calls")
def advisor_calls(response: Response, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    """Every stored opinion with how it has performed since (vs SPY), and the hit rate of finished calls."""
    response.headers["Cache-Control"] = "no-store"
    return advisor.list_calls(db)


@router.get("/lenses/{ticker}")
def investor_lenses(ticker: str, response: Response, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    """How the published methods of Graham, Buffett, Lynch and Templeton would look at this stock,
    calculated from Basira's data (no AI, nothing stored). Educational, open to every user."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return advisor.lenses(db, ticker)
    except advisor.AdvisorError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{ticker}")
def ask_advisor(ticker: str, horizon: int = 6, lang: str = "ar", db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Experimental: ask the AI for a buy / hold / avoid opinion on a stock that is already in the database.
    Admin-only lab, stored and scored later; not shown to normal users."""
    try:
        call = advisor.request_call(db, admin, ticker, horizon, lang)
    except advisor.AdvisorError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return next(c for c in advisor.list_calls(db)["calls"] if c["id"] == call.id)


@router.delete("/calls/{call_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_advisor_call(call_id: str, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    if not advisor.delete_call(db, call_id):
        raise HTTPException(status_code=404, detail="Not found")
