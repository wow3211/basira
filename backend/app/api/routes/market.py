from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.services.market_service import get_market_brief

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/brief")
def market_brief(
    response: Response,
    lang: str = "ar",
    force: bool = False,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """"What is happening in the world" - world/economy headlines explained
    by the AI: the events, what they can mean for markets and sectors, and
    what to watch. Cached; refreshed when new headlines arrive."""
    response.headers["Cache-Control"] = "no-store"
    return get_market_brief(db, lang, force)
