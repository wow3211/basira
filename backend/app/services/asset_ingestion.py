"""UC04 - Retrieve External Data: pulls a ticker's profile/prices/financials
from Alpha Vantage and upserts them into our own tables, so the rest of the
app (ratio engine, XAI, search) only ever reads from our database, never
calls the external API directly."""

from __future__ import annotations

from datetime import date as date_type, datetime

from sqlalchemy.orm import Session

from app.models.asset import Asset, Stock
from app.models.data_source import DataSource
from app.models.financial_statement import FinancialStatement
from app.models.news_article import NewsArticle
from app.models.price_record import PriceRecord
from app.services import alpha_vantage_client as av

PROVIDER_NAME = "alpha_vantage"


class IngestionError(Exception):
    """Raised when a ticker can't be ingested - bad symbol, no configured
    API key, or the provider itself failing (see AlphaVantageError)."""


def _normalize(name: str) -> str:
    return name.lower().replace(" ", "").replace("-", "").replace("_", "")


def _find_data_source(db: Session) -> DataSource | None:
    """Matches on a normalized name so it doesn't matter whether an admin
    typed "Alpha Vantage", "alpha-vantage" or "AlphaVantage" into the free-text
    provider name field in the Admin panel (UC10) - they all resolve to the
    same provider our ingestion code knows how to call."""
    for source in db.query(DataSource).all():
        if _normalize(source.provider_name) == _normalize(PROVIDER_NAME):
            return source
    return None


def _get_or_create_data_source(db: Session, api_key: str) -> DataSource:
    source = _find_data_source(db)
    if source is None:
        source = DataSource(
            provider_name=PROVIDER_NAME,
            api_key=api_key,
            endpoint_url=av.BASE_URL,
            status="active",
            last_validated=datetime.utcnow(),
        )
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def _resolve_api_key(db: Session, configured_key: str) -> str:
    """Prefers the key an admin configured via UC10 (Admin panel); falls
    back to ALPHA_VANTAGE_API_KEY from .env so solo/dev use works too."""
    source = _find_data_source(db)
    if source and source.api_key:
        return source.api_key
    if configured_key:
        return configured_key
    raise IngestionError(
        "No Alpha Vantage API key configured. Add one from the Admin panel "
        "(API keys tab) or set ALPHA_VANTAGE_API_KEY in backend/.env."
    )


def ingest_asset(db: Session, ticker: str, configured_key: str) -> Asset:
    """Fetches everything we currently model for `ticker` and upserts it.
    Safe to call repeatedly - existing rows are updated in place rather than
    duplicated (price rows are upserted per-date, one financial statement
    row per fiscal quarter)."""
    ticker = ticker.strip().upper()
    api_key = _resolve_api_key(db, configured_key)

    try:
        overview = av.get_company_overview(ticker, api_key)
        prices = av.get_daily_prices(ticker, api_key)
        financials = av.get_latest_quarterly_financials(ticker, api_key)
    except av.AlphaVantageError as exc:
        raise IngestionError(str(exc)) from exc

    # News sentiment is a nice-to-have on top of the three calls above, not
    # something the whole refresh should fail over - Alpha Vantage's free
    # tier has a hard 25-requests/day cap (see alpha_vantage_client.py), and
    # a user who's already spent that budget on price/financials shouldn't
    # get a 502 just because there's no quota left for the news call too.
    try:
        news_items = av.get_news_sentiment(ticker, api_key)
    except av.AlphaVantageError:
        news_items = []

    data_source = _get_or_create_data_source(db, api_key)

    asset = db.query(Asset).filter(Asset.ticker == ticker).first()
    if asset is None:
        asset = Stock(
            ticker=overview["ticker"],
            asset_name=overview["asset_name"],
            sector=overview["sector"],
            exchange=overview["exchange"],
            industry=overview["industry"],
            shares_outstanding=overview["shares_outstanding"],
        )
        db.add(asset)
    else:
        asset.asset_name = overview["asset_name"]
        asset.sector = overview["sector"]
        asset.exchange = overview["exchange"]
        if isinstance(asset, Stock):
            asset.industry = overview["industry"]
            asset.shares_outstanding = overview["shares_outstanding"]
    db.commit()
    db.refresh(asset)

    for record in prices:
        record_date = date_type.fromisoformat(record["date"])
        existing = (
            db.query(PriceRecord)
            .filter(PriceRecord.asset_id == asset.id, PriceRecord.date == record_date)
            .first()
        )
        if existing:
            existing.open_price = record["open_price"]
            existing.high_price = record["high_price"]
            existing.low_price = record["low_price"]
            existing.close_price = record["close_price"]
            existing.volume = record["volume"]
            existing.data_source_id = data_source.id
        else:
            db.add(
                PriceRecord(
                    asset_id=asset.id,
                    date=record_date,
                    open_price=record["open_price"],
                    high_price=record["high_price"],
                    low_price=record["low_price"],
                    close_price=record["close_price"],
                    volume=record["volume"],
                    data_source_id=data_source.id,
                )
            )

    if financials:
        existing_statement = (
            db.query(FinancialStatement)
            .filter(
                FinancialStatement.asset_id == asset.id,
                FinancialStatement.year == financials["year"],
                FinancialStatement.quarter == financials["quarter"],
            )
            .first()
        )
        if existing_statement:
            for field in ("revenue", "net_income", "total_debt", "total_equity", "current_assets", "current_liabilities"):
                setattr(existing_statement, field, financials[field])
            existing_statement.data_source_id = data_source.id
        else:
            db.add(
                FinancialStatement(
                    asset_id=asset.id,
                    year=financials["year"],
                    quarter=financials["quarter"],
                    revenue=financials["revenue"],
                    net_income=financials["net_income"],
                    total_debt=financials["total_debt"],
                    total_equity=financials["total_equity"],
                    current_assets=financials["current_assets"],
                    current_liabilities=financials["current_liabilities"],
                    data_source_id=data_source.id,
                )
            )

    for item in news_items:
        # Upsert by URL (a given article's URL is effectively its natural
        # key) so re-refreshing doesn't duplicate the same headline every
        # time it's still in Alpha Vantage's "latest" window.
        existing_article = (
            db.query(NewsArticle)
            .filter(NewsArticle.asset_id == asset.id, NewsArticle.url == item["url"])
            .first()
        )
        if existing_article:
            existing_article.sentiment_score = item["sentiment_score"]
            existing_article.data_source_id = data_source.id
        else:
            db.add(
                NewsArticle(
                    asset_id=asset.id,
                    headline=item["headline"],
                    source=item["source"],
                    url=item["url"],
                    publish_date=item["publish_date"],
                    sentiment_score=item["sentiment_score"],
                    data_source_id=data_source.id,
                )
            )

    db.commit()
    db.refresh(asset)
    return asset
