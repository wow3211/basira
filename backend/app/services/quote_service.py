"""Current price for the dashboard header and the watchlist (paid Alpha
Vantage plans only).

Stored prices are daily closes that change only when someone presses
refresh, so they can be days old. With a paid key, Basira asks Alpha
Vantage for the current quote instead. Each quote is cached for
CACHE_SECONDS and shared by all users, so many viewers of the same stock
cost one request a minute. The quote is shown, not stored: the chart, the
ratios and the thesis card keep using the stored daily data.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.services import alpha_vantage_client as av
from app.services.asset_ingestion import IngestionError, _resolve_api_key

CACHE_SECONDS = 60
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def enabled() -> bool:
    return bool(settings.alpha_vantage_premium)


def get_quote(db: Session, ticker: str) -> dict | None:
    """The current quote for a US ticker, or None when quotes are off, the
    stock is Saudi, or the provider gave nothing. `mode` says how fresh it
    is: realtime, delayed (15 minutes) or end_of_day."""
    if not enabled() or not ticker or ticker.upper().endswith(".SR"):
        return None
    ticker = ticker.upper()
    now = time.monotonic()
    with _lock:
        hit = _cache.get(ticker)
        if hit and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    try:
        api_key = _resolve_api_key(db, settings.alpha_vantage_api_key)
    except IngestionError:
        return None
    entitlement = (settings.alpha_vantage_entitlement or "").strip().lower()
    entitlement = entitlement if entitlement in ("delayed", "realtime") else ""
    quote, mode = None, entitlement or "end_of_day"
    try:
        quote = av.get_quote(ticker, api_key, entitlement or None)
    except av.AlphaVantageError:
        if entitlement:  # not activated yet: the end-of-day quote is still newer than an old stored close
            try:
                quote, mode = av.get_quote(ticker, api_key), "end_of_day"
            except av.AlphaVantageError:
                quote = None
    if quote is None:
        return None
    result = {**quote, "mode": mode, "fetched_at": datetime.utcnow().isoformat(timespec="seconds") + "Z", "source": "Alpha Vantage"}
    with _lock:
        _cache[ticker] = (now, result)
    return result


def clear() -> None:
    """Used by the tests."""
    with _lock:
        _cache.clear()
