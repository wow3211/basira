from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import limits
from app.database import get_db
from app.models.user import User
from app.services.market_service import get_market_brief, news_by_sector, watchlist_sector_news
from app.services.sector_study import GROUPS, custom_key, get_study, list_groups
from app.services.crisis_radar import get_radar
from app.services import sector_leaders

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/brief")
def market_brief(
    response: Response,
    lang: str = "ar",
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """"What is happening in the world" - world/economy headlines explained
    by the AI: the events, what they can mean for markets and sectors, and
    what to watch. Cached; refreshed when new headlines arrive."""
    response.headers["Cache-Control"] = "no-store"
    if force:
        limits.check_user_limit(user, "regenerate")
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


@router.get("/study/groups")
def sector_study_groups(lang: str = "ar", _user: User = Depends(get_current_user)):
    """The sectors / company groups that can be studied (plus a custom pick of 2-6 US tickers)."""
    return list_groups("en" if lang == "en" else "ar")


@router.get("/study")
def sector_study(
    response: Response,
    group: str = "ai_giants",
    tickers: str | None = None,
    lang: str = "ar",
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """A group of companies compared on official quarterly figures from SEC
    filings (revenue, net income, operating cash flow, capex, free cash flow),
    explained by the AI as a short thread. `tickers=AAPL,NVDA` compares your
    own pick of 2-6 US stocks instead of a ready group. `force` rewrites the
    thread; for admins it also re-reads the SEC figures (cached 12 hours)."""
    response.headers["Cache-Control"] = "no-store"
    if tickers:
        try:
            group = custom_key(tickers.split(","))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif group not in GROUPS:
        raise HTTPException(status_code=404, detail="Unknown group")
    if force:
        limits.check_user_limit(user, "regenerate")
    return get_study(db, group, lang, force, refresh_data=force and user.is_admin)


@router.get("/crises")
def crisis_radar(
    response: Response,
    lang: str = "ar",
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Current crises found in the world headlines, the known stocks each
    one can hurt or help (with the reason), what will decide it, and how
    those stocks behaved in the most similar past crisis (calculated from
    their stored price history). Educational; no recommendations."""
    response.headers["Cache-Control"] = "no-store"
    if force:
        limits.check_user_limit(user, "regenerate")
    return get_radar(db, lang, force)


@router.get("/leaders")
def top_performers(
    response: Response,
    period: str = "1y",
    lang: str = "ar",
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """The ten best-performing stocks of each sector in the US market over the
    chosen period (1m, 3m, ytd or 1y), from Basira's list of about 20 large US
    companies per sector. Past performance only; not a recommendation.
    `force` (admin only) rebuilds the data now instead of once a day."""
    response.headers["Cache-Control"] = "no-store"
    if force and not user.is_admin:
        raise HTTPException(status_code=403, detail="Only an admin can rebuild this list.")
    return sector_leaders.get_leaders(db, period, lang, force)
