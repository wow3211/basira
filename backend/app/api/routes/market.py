from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.services.market_service import get_market_brief, news_by_sector, watchlist_sector_news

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


@router.get("/news")
def market_news(
    response: Response,
    sector: str | None = None,
    lang: str = "ar",
    limit: int = 30,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """World headlines filtered by sector (energy, technology, financials...),
    with the number of headlines per sector for the filter chips."""
    response.headers["Cache-Control"] = "no-store"
    return news_by_sector(db, sector, lang, max(1, min(limit, 60)))


@router.get("/watchlist-news")
def my_watchlist_news(
    response: Response,
    lang: str = "ar",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """The industries in the signed-in user's watchlist, each with its stocks
    and the latest world headlines for that industry."""
    response.headers["Cache-Control"] = "no-store"
    return watchlist_sector_news(db, user, lang)
