from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config import settings
from app.database import get_db
from app.models.asset import Asset
from app.models.evidence import Evidence
from app.models.financial_ratio import FinancialRatio
from app.models.financial_statement import FinancialStatement
from app.models.news_article import NewsArticle
from app.models.price_record import PriceRecord
from app.models.user import User
from app.schemas.asset import AssetDetailOut, AssetSummaryOut, InvestmentThesisOut
from app.services import xai_engine
from app.services.asset_ingestion import IngestionError, ingest_asset

router = APIRouter(prefix="/api/assets", tags=["assets"])


def _asset_detail(db: Session, asset: Asset) -> AssetDetailOut:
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
        .limit(10)
        .all()
    )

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
        investment_thesis = InvestmentThesisOut(
            overall_assessment=thesis_card.overall_assessment,
            strengths=[e.description for e in evidence_items if e.category == "strength"],
            risks=[e.description for e in evidence_items if e.category == "risk"],
        )

    return AssetDetailOut.model_validate(
        {
            **AssetSummaryOut.model_validate(asset).model_dump(),
            "prices": prices,
            "financial_statements": statements,
            "financial_ratios": financial_ratios,
            "news_articles": news_articles,
            "investment_thesis": investment_thesis,
        }
    )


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
    ticker: str, response: Response, db: Session = Depends(get_db), _user: User = Depends(get_current_user)
):
    """UC02 - View Asset Dashboard. Reads only from our database - use the
    /refresh endpoint first for a ticker that isn't there yet."""
    # No-store for the same reason as /search above - this is exactly the
    # bug that made the freshly-added XAI thesis card look "missing" for a
    # ticker that had been searched before the feature was deployed: the
    # browser served its old cached response and never called the new code.
    response.headers["Cache-Control"] = "no-store"
    asset = db.query(Asset).filter(Asset.ticker == ticker.strip().upper()).first()
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{ticker}' isn't in our database yet - try refreshing it first.",
        )
    return _asset_detail(db, asset)


@router.post("/{ticker}/refresh", response_model=AssetDetailOut)
def refresh_asset(ticker: str, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    """UC04 - Retrieve External Data, triggered on demand: fetches `ticker`
    from Alpha Vantage right now and upserts it, so a stock nobody has
    searched for before becomes available immediately."""
    try:
        asset = ingest_asset(db, ticker, settings.alpha_vantage_api_key)
    except IngestionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return _asset_detail(db, asset)
