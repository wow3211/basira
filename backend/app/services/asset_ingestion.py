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
from app.services import sahmk_client as sahmk

PROVIDER_NAME = "alpha_vantage"
SAHMK_PROVIDER_NAME = "sahmk"


class IngestionError(Exception):
    """Raised when a ticker can't be ingested - bad symbol, no configured
    API key, or the provider itself failing (see AlphaVantageError)."""


def _normalize(name: str) -> str:
    return name.lower().replace(" ", "").replace("-", "").replace("_", "")


def _find_data_source(db: Session, provider: str = PROVIDER_NAME) -> DataSource | None:
    """Matches on a normalized name so it doesn't matter whether an admin
    typed "Alpha Vantage", "alpha-vantage" or "AlphaVantage" into the free-text
    provider name field in the Admin panel (UC10) - they all resolve to the
    same provider our ingestion code knows how to call."""
    for source in db.query(DataSource).all():
        if _normalize(source.provider_name) == _normalize(provider):
            return source
    return None


def _get_or_create_data_source(
    db: Session, api_key: str, provider: str = PROVIDER_NAME, endpoint: str = av.BASE_URL
) -> DataSource:
    source = _find_data_source(db, provider)
    if source is None:
        source = DataSource(
            provider_name=provider,
            api_key=api_key,
            endpoint_url=endpoint,
            status="active",
            last_validated=datetime.utcnow(),
        )
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def _resolve_api_key(db: Session, configured_key: str, provider: str = PROVIDER_NAME) -> str:
    """Prefers the key an admin configured via UC10 (Admin panel); falls
    back to the provider's key from .env so solo/dev use works too."""
    source = _find_data_source(db, provider)
    if source and source.api_key:
        return source.api_key
    if configured_key:
        return configured_key
    if provider == SAHMK_PROVIDER_NAME:
        raise IngestionError(
            "No Sahmk API key configured (needed for Saudi stocks). Add one from the Admin panel "
            "(API keys tab, provider name \"Sahmk\") or set SAHMK_API_KEY in backend/.env."
        )
    raise IngestionError(
        "No Alpha Vantage API key configured. Add one from the Admin panel "
        "(API keys tab) or set ALPHA_VANTAGE_API_KEY in backend/.env."
    )


def _upsert_prices(db: Session, asset: Asset, prices: list[dict], data_source: DataSource) -> None:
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


def _upsert_statement(db: Session, asset: Asset, financials: dict | None, data_source: DataSource) -> None:
    if not financials:
        return
    existing_statement = (
        db.query(FinancialStatement)
        .filter(
            FinancialStatement.asset_id == asset.id,
            FinancialStatement.year == financials["year"],
            FinancialStatement.quarter == financials["quarter"],
        )
        .first()
    )
    fields = ("revenue", "net_income", "total_debt", "total_equity", "current_assets", "current_liabilities")
    if existing_statement:
        for field in fields:
            setattr(existing_statement, field, financials[field])
        existing_statement.data_source_id = data_source.id
    else:
        db.add(
            FinancialStatement(
                asset_id=asset.id,
                year=financials["year"],
                quarter=financials["quarter"],
                data_source_id=data_source.id,
                **{field: financials[field] for field in fields},
            )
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

    _upsert_prices(db, asset, prices, data_source)
    _upsert_statement(db, asset, financials, data_source)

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


def ingest_saudi_asset(db: Session, ticker: str, configured_key: str) -> Asset:
    """Saudi (Tadawul) counterpart of ingest_asset(), backed by Sahmk.

    Only the quote and company profile are required - those work on Sahmk's
    free plan. Daily history and the latest annual financial statement are
    added when the key's plan includes them (a plan-limited call is skipped,
    not treated as a failure), so a free key still gives a price and a
    Starter key gives the chart + XAI thesis card too. There's no news feed
    for Saudi tickers."""
    code = sahmk.parse_saudi_ticker(ticker)
    if code is None:
        raise IngestionError(f"'{ticker}' isn't a valid Saudi stock code (expected 4 digits, e.g. 2222).")
    stored_ticker = f"{code}.SR"
    api_key = _resolve_api_key(db, configured_key, SAHMK_PROVIDER_NAME)

    try:
        quote = sahmk.get_quote(code, api_key)
        try:
            company = sahmk.get_company(code, api_key)
        except sahmk.SahmkPlanError:
            company = {}
    except sahmk.SahmkError as exc:
        raise IngestionError(str(exc)) from exc

    history: list[dict] = []
    financials = None
    try:
        history = sahmk.get_daily_history(code, api_key)
    except sahmk.SahmkError:
        pass  # plan without history (or a transient failure): fall back to the quote alone
    try:
        financials = sahmk.get_latest_financials(code, api_key)
    except sahmk.SahmkError:
        pass

    data_source = _get_or_create_data_source(db, api_key, SAHMK_PROVIDER_NAME, sahmk.BASE_URL)

    name = quote.get("name_en") or company.get("name_en") or quote.get("name") or stored_ticker
    sector = company.get("sector_name")
    shares = (company.get("fundamentals") or {}).get("shares_outstanding")

    asset = db.query(Asset).filter(Asset.ticker == stored_ticker).first()
    if asset is None:
        asset = Stock(
            ticker=stored_ticker,
            asset_name=name,
            sector=sector,
            exchange="Tadawul",
            industry=None,
            shares_outstanding=int(shares) if shares else None,
        )
        db.add(asset)
    else:
        asset.asset_name = name
        asset.sector = sector or asset.sector
        asset.exchange = "Tadawul"
        if isinstance(asset, Stock) and shares:
            asset.shares_outstanding = int(shares)
    db.commit()
    db.refresh(asset)

    # Today's bar from the live (15-min delayed on Free) quote, so even a
    # history-less plan has a latest price to show; it overrides the EOD bar
    # for the same date, which is fine - it's the fresher number.
    bars = list(history)
    price = quote.get("price")
    if price is not None:
        quote_day = (quote.get("updated_at") or datetime.utcnow().isoformat())[:10]
        bars = [b for b in bars if b["date"] != quote_day]
        bars.insert(
            0,
            {
                "date": quote_day,
                "open_price": float(quote.get("open") or price),
                "high_price": float(quote.get("high") or price),
                "low_price": float(quote.get("low") or price),
                "close_price": float(price),
                "volume": int(quote.get("volume") or 0),
            },
        )
    _upsert_prices(db, asset, bars, data_source)
    _upsert_statement(db, asset, financials, data_source)

    db.commit()
    db.refresh(asset)
    return asset
