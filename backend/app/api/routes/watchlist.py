"""UC06 - Manage Watchlist. One watchlist per user (created lazily on first
add), holding WatchlistItem rows that point at assets already in our DB."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.asset import Asset
from app.models.price_record import PriceRecord
from app.models.user import User
from app.models.watchlist import Watchlist, WatchlistItem
from app.schemas.watchlist import WatchlistItemOut

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


def _get_watchlist(db: Session, user: User, create: bool) -> Watchlist | None:
    watchlist = db.query(Watchlist).filter(Watchlist.user_id == user.id).first()
    if watchlist is None and create:
        watchlist = Watchlist(user_id=user.id)
        db.add(watchlist)
        db.commit()
        db.refresh(watchlist)
    return watchlist


def _find_asset(db: Session, ticker: str) -> Asset:
    asset = db.query(Asset).filter(Asset.ticker == ticker.strip().upper()).first()
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{ticker}' isn't in our database yet - search for it first.",
        )
    return asset


def _quote_fields(db: Session, ticker: str) -> dict:
    from app.services import quote_service

    quote = quote_service.get_quote(db, ticker)
    if not quote:
        return {}
    return {"quote_price": quote["price"], "quote_change_pct": quote.get("change_pct"), "quote_mode": quote["mode"]}


def _item_out(db: Session, item: WatchlistItem) -> WatchlistItemOut:
    asset = item.asset
    latest = (
        db.query(PriceRecord)
        .filter(PriceRecord.asset_id == asset.id)
        .order_by(PriceRecord.date.desc())
        .first()
    )
    return WatchlistItemOut(
        ticker=asset.ticker,
        asset_name=asset.asset_name,
        sector=asset.sector,
        exchange=asset.exchange,
        date_added=item.date_added,
        latest_close=latest.close_price if latest else None,
        currency=asset.currency,
        latest_price_date=latest.date.isoformat() if latest else None,
        **_quote_fields(db, asset.ticker),
    )


@router.get("", response_model=list[WatchlistItemOut])
def list_watchlist(response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    watchlist = _get_watchlist(db, user, create=False)
    if watchlist is None:
        return []
    items = sorted(watchlist.items, key=lambda i: i.date_added, reverse=True)
    return [_item_out(db, item) for item in items]


@router.post("/{ticker}", response_model=WatchlistItemOut, status_code=status.HTTP_201_CREATED)
def add_to_watchlist(ticker: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    asset = _find_asset(db, ticker)
    watchlist = _get_watchlist(db, user, create=True)
    existing = (
        db.query(WatchlistItem)
        .filter(WatchlistItem.watchlist_id == watchlist.id, WatchlistItem.asset_id == asset.id)
        .first()
    )
    if existing:
        # Alternative flow from the report: no duplicates.
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already in your watchlist")
    item = WatchlistItem(watchlist_id=watchlist.id, asset_id=asset.id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return _item_out(db, item)


@router.delete("/{ticker}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(ticker: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    asset = _find_asset(db, ticker)
    watchlist = _get_watchlist(db, user, create=False)
    item = None
    if watchlist is not None:
        item = (
            db.query(WatchlistItem)
            .filter(WatchlistItem.watchlist_id == watchlist.id, WatchlistItem.asset_id == asset.id)
            .first()
        )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not in your watchlist")
    db.delete(item)
    db.commit()
