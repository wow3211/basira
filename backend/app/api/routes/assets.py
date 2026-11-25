from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core import limits
from app.api.deps import get_current_user
from app.config import settings
from app.database import get_db
from app.models.asset import Asset
from app.models.company_insight import CompanyInsight
from app.models.evidence import Evidence
from app.models.financial_ratio import FinancialRatio
from app.models.financial_statement import FinancialStatement
from app.models.news_article import NewsArticle
from app.models.price_record import PriceRecord
from app.models.user import User
from app.schemas.asset import AssetDetailOut, AssetSummaryOut, InvestmentThesisOut
from app.services import search_log
from app.services import alpha_vantage_client as av
from app.services import ai_analyst, symbol_lookup, valuation_engine, xai_engine
from app.services.news_engine import dedupe_rows, terms_for_asset
from app.services.ratio_engine import explain_en
from app.services import sahmk_client
from app.services.asset_ingestion import (
    IngestionError,
    _resolve_api_key,
    ingest_asset,
    ingest_saudi_asset,
    resolve_ai_key,
)

router = APIRouter(prefix="/api/assets", tags=["assets"])


def _num(value) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _key_stats(price: float | None, fundamentals: dict) -> dict:
    """EPS, P/E, dividend per share and dividend yield from the stored
    fundamentals. P/E is only meaningful for a company with positive
    earnings, so it is left empty for a loss-making one."""
    eps = _num(fundamentals.get("eps"))
    dividend = _num(fundamentals.get("dividend_per_share"))
    pe = None
    if price and eps and eps > 0:
        pe = price / eps
    elif eps is None:
        stored = _num(fundamentals.get("pe_ratio"))
        pe = stored if stored and stored > 0 else None
    dividend_yield = dividend / price * 100 if price and dividend is not None and dividend >= 0 else None
    return {"eps": eps, "pe_ratio": pe, "dividend_per_share": dividend, "dividend_yield_pct": dividend_yield}


def _asset_detail(db: Session, asset: Asset, lang: str = "ar") -> AssetDetailOut:
    prices = (
        db.query(PriceRecord)
        .filter(PriceRecord.asset_id == asset.id)
        .order_by(PriceRecord.date.desc())
        .limit(30)
        .all()
    )
    statements = (
        db.query(FinancialStatement)
        .filter(FinancialStatement.asset_id == asset.id)
        .order_by(FinancialStatement.year.desc(), FinancialStatement.quarter.desc())
        .limit(4)
        .all()
    )
    # UC03 (news-sentiment half) - shown independently of the thesis card
    # below, so the user can see the actual recent news the XAI considered
    # (including neutral/unscored articles) rather than only the ones that
    # became a strength/risk bullet.
    news_articles = (
        db.query(NewsArticle)
        .filter(NewsArticle.asset_id == asset.id)
        .order_by(NewsArticle.publish_date.desc())
        .limit(40)
        .all()
    )
    news_articles = dedupe_rows(news_articles, 10, about=terms_for_asset(asset))

    # UC03 - (re)generate the XAI thesis card from the latest statement
    # every time the dashboard is loaded, so it never goes stale after a
    # /refresh brings in a newer quarter. Returns None if there's no
    # financial statement yet (the report's "insufficient data" alt flow).
    thesis_card = xai_engine.generate_thesis(db, asset.id)
    financial_ratios: list[FinancialRatio] = []
    investment_thesis: InvestmentThesisOut | None = None
    if thesis_card is not None and statements:
        financial_ratios = (
            db.query(FinancialRatio)
            .filter(FinancialRatio.financial_statement_id == statements[0].id)
            .all()
        )
        evidence_items = db.query(Evidence).filter(Evidence.thesis_card_id == thesis_card.id).all()
        ratios_by_id = {r.id: r for r in financial_ratios}

        def describe(e: Evidence) -> str:
            ratio = ratios_by_id.get(e.financial_ratio_id)
            if lang == "en" and ratio is not None:
                text = explain_en(ratio.ratio_name, ratio.risk_label, ratio.value)
                if text:
                    return f"{ratio.ratio_name} = {ratio.value:.2f} ({ratio.risk_label} risk): {text}"
            return e.description

        investment_thesis = InvestmentThesisOut(
            overall_assessment=thesis_card.overall_assessment,
            strengths=[describe(e) for e in evidence_items if e.category == "strength"],
            risks=[describe(e) for e in evidence_items if e.category == "risk"],
        )
        if lang == "en":
            financial_ratios = [
                {
                    "ratio_name": r.ratio_name,
                    "value": r.value,
                    "risk_label": r.risk_label,
                    "explanation": explain_en(r.ratio_name, r.risk_label, r.value) or r.explanation,
                }
                for r in financial_ratios
            ]

    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    ceo = None
    valuation = None
    key_stats = None
    if insight is not None:
        if insight.ceo_name:
            ceo = {
                "name": insight.ceo_name,
                "name_ar": insight.ceo_name_ar,
                "since": insight.ceo_since,
                "source_url": insight.ceo_source_url,
            }
        if insight.fundamentals:
            valuation = valuation_engine.assess(
                prices[0].close_price if prices else None, insight.fundamentals, asset.sector
            )
            key_stats = _key_stats(prices[0].close_price if prices else None, insight.fundamentals)

    return AssetDetailOut.model_validate(
        {
            **AssetSummaryOut.model_validate(asset).model_dump(),
            "ceo": ceo,
            "valuation": valuation,
            "ai_available": resolve_ai_key(db) is not None,
            "shares_outstanding": getattr(asset, "shares_outstanding", None),
            "key_stats": key_stats,
            "price_source": "Sahmk" if asset.ticker.endswith(".SR") else "Alpha Vantage",
            "data_updated_at": insight.data_updated_at if insight is not None else None,
            "prices": prices,
            "financial_statements": statements,
            "financial_ratios": financial_ratios,
            "news_articles": news_articles,
            "investment_thesis": investment_thesis,
        }
    )


@router.get("/resolve")
def resolve_symbol(
    q: str,
    response: Response,
    remote: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Turns a typed name ("apple", "ابل", "s&p 500") into ticker candidates.
    Our curated list answers first and costs nothing; only when it has no
    match and `remote=true` do we spend one Alpha Vantage SYMBOL_SEARCH call
    (the free tier is only 25 requests/day, so typing-as-you-go suggestions
    never set `remote`)."""
    response.headers["Cache-Control"] = "no-store"
    q = q.strip()
    if not q:
        return []
    matches = symbol_lookup.lookup(q)
    if matches or not remote:
        if remote:  # an explicit search (not typing-as-you-go): record it for the admin report
            search_log.log_query(db, user, q, True, matches[0]["ticker"])
        return matches
    try:
        key = _resolve_api_key(db, settings.alpha_vantage_api_key)
        found = av.search_symbols(q, key)
    except Exception:  # noqa: BLE001 - suggestions are best-effort; caller falls back to the raw text
        found = []
    search_log.log_query(db, user, q, bool(found), found[0]["ticker"] if found else None)
    return found


@router.get("/search", response_model=list[AssetSummaryOut])
def search_assets(
    q: str, response: Response, db: Session = Depends(get_db), _user: User = Depends(get_current_user)
):
    """UC01 - Search for an Asset. Only searches what's already in our own
    database (nothing external here) - a ticker that's never been looked up
    before won't show up until GET /api/assets/{ticker} ingests it."""
    # No-store: the browser must not cache this GET, otherwise a repeat
    # search for the same query string after new data was ingested (or after
    # a code update that changes the response shape, as happened live during
    # UC03 development) silently serves the stale cached body instead of
    # hitting the server at all - very confusing to debug from the outside.
    response.headers["Cache-Control"] = "no-store"
    q = q.strip()
    if not q:
        return []
    like = f"%{q}%"
    return (
        db.query(Asset)
        .filter(or_(Asset.ticker.ilike(like), Asset.asset_name.ilike(like)))
        .order_by(Asset.ticker)
        .limit(20)
        .all()
    )


@router.get("/{ticker}", response_model=AssetDetailOut)
def get_asset(
    ticker: str,
    response: Response,
    lang: str = "ar",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """UC02 - View Asset Dashboard. Reads only from our database - use the
    /refresh endpoint first for a ticker that isn't there yet."""
    # No-store for the same reason as /search above - this is exactly the
    # bug that made the freshly-added XAI thesis card look "missing" for a
    # ticker that had been searched before the feature was deployed: the
    # browser served its old cached response and never called the new code.
    response.headers["Cache-Control"] = "no-store"
    asset = db.query(Asset).filter(Asset.ticker == sahmk_client.canonical_ticker(ticker)).first()
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{ticker}' isn't in our database yet - try refreshing it first.",
        )
    search_log.log_lookup(db, user, asset.ticker, "view")
    return _asset_detail(db, asset, lang)


@router.post("/{ticker}/refresh", response_model=AssetDetailOut)
def refresh_asset(
    ticker: str, lang: str = "ar", db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    """UC04 - Retrieve External Data, triggered on demand: fetches `ticker`
    from Alpha Vantage right now and upserts it, so a stock nobody has
    searched for before becomes available immediately. Limited per user,
    because the free data plan is shared by the whole site."""
    limits.check_user_limit(user, "refresh")
    try:
        if sahmk_client.parse_saudi_ticker(ticker):
            asset = ingest_saudi_asset(db, ticker, settings.sahmk_api_key)
        else:
            asset = ingest_asset(db, ticker, settings.alpha_vantage_api_key)
    except IngestionError as exc:
        search_log.log_query(db, user, ticker, False)  # a ticker the providers don't know
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    search_log.log_lookup(db, user, asset.ticker, "fetch")
    return _asset_detail(db, asset, lang)


@router.get("/{ticker}/brief")
def get_ai_brief(
    ticker: str,
    response: Response,
    lang: str = "ar",
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """AI company brief (Claude): value drivers, plans, current challenges and
    a plain reading of the fair value - every point cites its source. Cached
    per language; `force=true` rewrites it. `available=false` means no
    Anthropic key is configured yet."""
    from app.services.brief_service import get_brief

    response.headers["Cache-Control"] = "no-store"
    asset = db.query(Asset).filter(Asset.ticker == sahmk_client.canonical_ticker(ticker)).first()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"'{ticker}' isn't in our database yet.")
    if force:
        limits.check_user_limit(user, "regenerate")
    return get_brief(db, asset, lang, force)


@router.get("/{ticker}/quote")
def get_current_quote(
    ticker: str, response: Response, db: Session = Depends(get_db), _user: User = Depends(get_current_user)
):
    """Current price from Alpha Vantage (paid plans only; cached 60 s and
    shared by all users). `available=false` when quotes are off."""
    from app.services import quote_service

    response.headers["Cache-Control"] = "no-store"
    quote = quote_service.get_quote(db, sahmk_client.canonical_ticker(ticker))
    return {"available": quote is not None, "quote": quote}


_RANGE_DAYS = {"3m": 92, "6m": 183, "1y": 366, "5y": 1827, "max": None}


@router.get("/{ticker}/history")
def get_price_history(
    ticker: str,
    response: Response,
    range: str = "1y",  # noqa: A002 - matches the query parameter name
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Closing prices for the chart's range buttons. 3M uses the stored daily
    bars; longer ranges use the weekly history (split-adjusted for US
    stocks). Reads the database only - no provider calls here."""
    from datetime import date, timedelta

    response.headers["Cache-Control"] = "no-store"
    asset = db.query(Asset).filter(Asset.ticker == sahmk_client.canonical_ticker(ticker)).first()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"'{ticker}' isn't in our database yet.")
    key = range.lower() if range.lower() in _RANGE_DAYS else "1y"
    days = _RANGE_DAYS[key]
    cutoff = (date.today() - timedelta(days=days)).isoformat() if days else "0000"

    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    weekly = (insight.price_history if insight else None) or []
    daily = [
        {"date": r.date.isoformat(), "close": r.close_price}
        for r in db.query(PriceRecord).filter(PriceRecord.asset_id == asset.id).order_by(PriceRecord.date.desc()).all()
    ]
    use_daily = key in ("3m", "6m") or not weekly
    source = daily if use_daily else weekly
    points = [p for p in source if p["date"] >= cutoff]
    points.sort(key=lambda p: p["date"])
    # Weekly data can lag a few days behind the daily bars - end on today's close.
    if not use_daily and daily and points and daily[0]["date"] > points[-1]["date"]:
        points.append(daily[0])
    return {
        "range": key,
        "interval": "daily" if use_daily else "weekly",
        "points": points,
        "available_ranges": [r for r, d in _RANGE_DAYS.items() if r in ("3m", "6m") or weekly],
    }
