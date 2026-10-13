from datetime import datetime

from pydantic import BaseModel


class WatchlistItemOut(BaseModel):
    """One saved asset on the user's watchlist, with just enough of the
    latest price to render a useful row without opening the full dashboard."""

    ticker: str
    asset_name: str
    sector: str | None
    exchange: str | None
    date_added: datetime
    latest_close: float | None
    currency: str = "USD"
    latest_price_date: str | None
