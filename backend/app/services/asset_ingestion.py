"""UC04 - Retrieve External Data: pulls a ticker's profile/prices/financials
from Alpha Vantage and upserts them into our own tables, so the rest of the
app (ratio engine, XAI, search) only ever reads from our database, never
calls the external API directly."""

from __future__ import annotations

from datetime import date as date_type, datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.models.asset import Asset, Stock
from app.models.company_insight import CompanyInsight
from app.models.data_source import DataSource
from app.models.financial_statement import FinancialStatement
from app.models.news_article import NewsArticle
from app.models.price_record import PriceRecord
from app.services import ai_analyst
from app.services import alpha_vantage_client as av
from app.services import news_feed_client
from app.services import sahmk_client as sahmk
from app.services import wikidata_client
from app.services import symbol_lookup
from app.services.news_engine import company_terms, select_articles

CEO_RECHECK_DAYS = 30
HISTORY_RECHECK_DAYS = 7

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
    same provider our ingestion code knows how to call. A longer name that
    contains the provider ("Alpha Vantage Premium") counts too; when several
    rows match, the most recently saved key wins."""
    matches = [s for s in db.query(DataSource).all() if provider_matches(s.provider_name, provider)]
    if not matches:
        return None
    return max(matches, key=lambda s: s.last_validated or datetime.min)


def provider_matches(name: str | None, provider: str) -> bool:
    """True when an admin-typed provider name refers to `provider`."""
    return _normalize(provider) in _normalize(name or "")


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


def resolve_ai_key(db: Session) -> str | None:
    """Anthropic (Claude) key: Admin panel first (provider "Anthropic" or
    "Claude"), then ANTHROPIC_API_KEY in .env. None = AI features off."""
    # Lenient on purpose: admins type the provider name freely ("Claude API",
    # "Anthropic key", ...), and every Anthropic key starts with "sk-ant-".
    for source in db.query(DataSource).all():
        name = _normalize(source.provider_name)
        key = (source.api_key or "").strip()
        if not key or source.status == "invalid":
            continue
        if "anthropic" in name or "claude" in name or key.startswith("sk-ant-"):
            return key
    return settings.anthropic_api_key or None


def _get_insight(db: Session, asset: Asset) -> CompanyInsight:
    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    if insight is None:
        insight = CompanyInsight(asset_id=asset.id)
        db.add(insight)
        db.flush()
    return insight


def _update_insight(db: Session, asset: Asset, fundamentals: dict, description: str | None) -> None:
    """Stores the valuation inputs and, at most once a month, looks up the CEO.
    The CEO lookup is best-effort: if Wikidata is down we keep what we had."""
    insight = _get_insight(db, asset)
    insight.fundamentals = {k: v for k, v in fundamentals.items() if v is not None}
    if description:
        insight.description = description[:4000]
    insight.data_updated_at = datetime.utcnow()

    stale = insight.ceo_checked_at is None or (datetime.utcnow() - insight.ceo_checked_at).days >= CEO_RECHECK_DAYS
    if stale:
        try:
            ceo = wikidata_client.get_ceo(asset.ticker)
        except wikidata_client.WikidataError:
            ceo = "error"
        if ceo != "error":
            insight.ceo_checked_at = datetime.utcnow()
            if ceo:
                insight.ceo_name = ceo["name"]
                insight.ceo_name_ar = ceo.get("name_ar")
                insight.ceo_since = ceo.get("since")
                insight.ceo_source_url = ceo.get("company_url")
    db.commit()


def _refresh_long_history(db: Session, asset: Asset, fetch) -> None:
    """Weekly closes for the 1Y/5Y/Max chart. One extra provider call, so it
    runs at most once a week per stock; a failure keeps the old history."""
    insight = _get_insight(db, asset)
    fresh = insight.price_history_at and (datetime.utcnow() - insight.price_history_at).days < HISTORY_RECHECK_DAYS
    if fresh and insight.price_history:
        return
    try:
        points = fetch()
    except Exception:  # noqa: BLE001 - optional data; any provider error just skips it
        return
    if points:
        insight.price_history = points[:1600]
        insight.price_history_at = datetime.utcnow()
        db.commit()


def _upsert_news(db: Session, asset: Asset, items: list[dict], data_source_id: str | None, method: str) -> None:
    """Upsert by URL so re-refreshing never duplicates an article; the
    caller has already deduped/filtered the batch with select_articles()."""
    for item in items:
        existing = (
            db.query(NewsArticle)
            .filter(NewsArticle.asset_id == asset.id, NewsArticle.url == item["url"])
            .first()
        )
        fields = {
            "sentiment_score": item.get("sentiment_score"),
            "relevance_score": item.get("relevance_score"),
            "summary": item.get("summary"),
            "language": item.get("language"),
            "sentiment_method": method if item.get("sentiment_score") is not None else None,
        }
        if existing:
            for key, value in fields.items():
                setattr(existing, key, value)
            existing.data_source_id = data_source_id
        else:
            db.add(
                NewsArticle(
                    asset_id=asset.id,
                    headline=item["headline"][:500],
                    source=item["source"][:120],
                    url=item["url"][:1000],
                    publish_date=item["publish_date"],
                    data_source_id=data_source_id,
                    **fields,
                )
            )
    db.commit()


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
        prices = av.get_daily_prices(ticker, api_key, limit=100)  # ~3 months for the 3M chart
        financials = av.get_latest_quarterly_financials(ticker, api_key)
    except av.AlphaVantageError as exc:
        raise IngestionError(str(exc)) from exc

    # News sentiment is a nice-to-have on top of the three calls above, not
    # something the whole refresh should fail over - Alpha Vantage's free
    # tier has a hard 25-requests/day cap (see alpha_vantage_client.py), and
    # a user who's already spent that budget on price/financials shouldn't
    # get a 502 just because there's no quota left for the news call too.
    try:
        about = company_terms(ticker, overview.get("asset_name"), *symbol_lookup.aliases_for(ticker))
        news_items = select_articles(av.get_news_sentiment(ticker, api_key), about=about)
    except av.AlphaVantageError:
        news_items = []
    # Free-cash-flow history for the DCF fair-value method - optional too.
    try:
        cash_flows = av.get_cash_flow_history(ticker, api_key)
    except av.AlphaVantageError:
        cash_flows = []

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

    _upsert_news(db, asset, news_items, data_source.id, "provider")
    _update_insight(
        db,
        asset,
        {
            "eps": overview.get("eps"),
            "book_value_per_share": overview.get("book_value_per_share"),
            "analyst_target_price": overview.get("analyst_target_price"),
            "pe_ratio": overview.get("pe_ratio"),
            "dividend_per_share": overview.get("dividend_per_share"),
            "revenue_ttm": overview.get("revenue_ttm"),
            "revenue_growth_yoy": overview.get("revenue_growth_yoy"),
            "earnings_growth_yoy": overview.get("earnings_growth_yoy"),
            "shares_outstanding": overview.get("shares_outstanding"),
            "cash": (financials or {}).get("cash"),
            "interest_bearing_debt": (financials or {}).get("interest_bearing_debt"),
            "cash_flow_history": cash_flows or None,
            "year_ago": (financials or {}).get("year_ago"),
        },
        overview.get("description"),
    )
    _refresh_long_history(db, asset, lambda: av.get_weekly_history(ticker, api_key))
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
        history = sahmk.get_daily_history(code, api_key, days=120)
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

    name_ar = quote.get("name") or company.get("name")
    _ingest_saudi_news(db, asset, name_ar, quote.get("name_en") or company.get("name_en"), code)

    fund = company.get("fundamentals") or {}
    share_count = float(shares) if shares else None
    net_income = (financials or {}).get("net_income")
    equity = (financials or {}).get("total_equity")
    _update_insight(
        db,
        asset,
        {
            "eps": _num(fund.get("eps")) or (net_income / share_count if net_income is not None and share_count else None),
            "book_value_per_share": _num(fund.get("book_value_per_share") or fund.get("book_value"))
            or (equity / share_count if equity is not None and share_count else None),
            "pe_ratio": _num(fund.get("pe_ratio") or fund.get("pe")),
            "dividend_per_share": _num(fund.get("dividend_per_share")),
            "shares_outstanding": share_count,
            "cash": (financials or {}).get("cash"),
            "interest_bearing_debt": (financials or {}).get("interest_bearing_debt"),
            "cash_flow_history": (financials or {}).get("cash_flow_history") or None,
            "year_ago": (financials or {}).get("year_ago"),
            "name_ar": name_ar,
        },
        company.get("description") or company.get("description_en"),
    )
    _refresh_long_history(db, asset, lambda: sahmk.get_long_history(code, api_key))
    db.refresh(asset)
    return asset


def _num(value) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _ingest_saudi_news(db: Session, asset: Asset, name_ar: str | None, name_en: str | None, code: str) -> None:
    """Arabic headlines from the news feed; scored by Claude when a key is
    configured (irrelevant ones dropped), otherwise stored unscored."""
    try:
        items = news_feed_client.fetch_saudi_news(name_ar, name_en, code)
    except news_feed_client.NewsFeedError:
        return
    method = "ai"
    ai_key = resolve_ai_key(db)
    if ai_key and items:
        try:
            scores = ai_analyst.score_headlines(ai_key, name_en or name_ar or code, [i["headline"] for i in items])
            by_id = {s["id"]: s for s in scores}
            for idx, item in enumerate(items):
                if idx in by_id:
                    item["relevance_score"] = by_id[idx]["relevance"]
                    item["sentiment_score"] = by_id[idx]["sentiment"]
            items = [i for i in items if i["relevance_score"] is None or i["relevance_score"] >= av.MIN_RELEVANCE]
        except ai_analyst.AIError:
            pass
    about = company_terms(asset.ticker, name_ar, name_en, asset.asset_name, *symbol_lookup.aliases_for(asset.ticker))
    _upsert_news(db, asset, select_articles(items, about=about), None, method)
