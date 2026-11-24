"""Builds (or returns the cached) AI company brief for one asset.

The brief is cached per language on CompanyInsight and only regenerated when
the company's data was refreshed after it was written - so opening the same
stock again costs nothing, and the cost (~2-3 US cents per brief) is only paid
when there is something new to read.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.asset import Asset
from app.models.company_insight import CompanyInsight
from app.models.financial_statement import FinancialStatement
from app.models.news_article import NewsArticle
from app.models.price_record import PriceRecord
from app.services import ai_analyst, valuation_engine
from app.services.asset_ingestion import resolve_ai_key
from app.services.news_engine import dedupe_rows, terms_for_asset
from app.services.ratio_engine import compute_ratios


def get_brief(db: Session, asset: Asset, lang: str, force: bool = False) -> dict:
    lang = "en" if lang == "en" else "ar"
    api_key = resolve_ai_key(db)
    if not api_key:
        return {"available": False, "brief": None}

    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    if insight is None:
        insight = CompanyInsight(asset_id=asset.id)
        db.add(insight)
        db.flush()

    cached = (insight.ai_brief or {}).get(lang)
    data_stamp = insight.data_updated_at.isoformat(timespec="seconds") if insight.data_updated_at else ""
    fresh = (cached or {}).get("version") == ai_analyst.BRIEF_VERSION
    # World news moves daily, so a brief is also rewritten once it is a day old.
    day_ago = (datetime.utcnow() - timedelta(days=1)).isoformat(timespec="seconds")
    recent = (cached or {}).get("generated_at", "") >= day_ago
    if cached and fresh and recent and not force and (cached.get("generated_at") or "") >= data_stamp:
        return {"available": True, "brief": cached, "cached": True}

    context, valid_ids, sources = _context(db, asset, insight)
    try:
        brief = ai_analyst.generate_brief(api_key, lang, context, valid_ids, model=settings.anthropic_model)
    except ai_analyst.AIError as exc:
        return {"available": True, "brief": cached, "cached": bool(cached), "error": str(exc)}

    brief["sources"] = sources
    insight.ai_brief = {**(insight.ai_brief or {}), lang: brief}  # new dict so the JSON change is saved
    db.commit()
    return {"available": True, "brief": brief, "cached": False}


def _context(db: Session, asset: Asset, insight: CompanyInsight, include_world: bool = True):
    prices = (
        db.query(PriceRecord).filter(PriceRecord.asset_id == asset.id).order_by(PriceRecord.date.desc()).limit(100).all()
    )
    price = None
    if prices:
        month = prices[min(len(prices), 22) - 1].close_price  # ~1 month of trading days
        price = {
            "close": prices[0].close_price,
            "date": prices[0].date.isoformat(),
            "change_30d_pct": (prices[0].close_price - month) / month * 100 if month else None,
        }

    statement_row = (
        db.query(FinancialStatement)
        .filter(FinancialStatement.asset_id == asset.id)
        .order_by(FinancialStatement.year.desc(), FinancialStatement.quarter.desc())
        .first()
    )
    statement, ratios = None, []
    if statement_row is not None:
        period = f"FY{statement_row.year}" if asset.currency == "SAR" else f"Q{statement_row.quarter} {statement_row.year}"
        statement = {
            "period": period,
            "revenue": statement_row.revenue,
            "net_income": statement_row.net_income,
            "total_debt": statement_row.total_debt,
            "total_equity": statement_row.total_equity,
        }
        ratios = [
            {"ratio_name": r.ratio_name, "value": r.value, "risk_label": r.risk_label}
            for r in compute_ratios(statement_row)
        ]

    fundamentals = insight.fundamentals or {}
    valuation = (
        valuation_engine.assess(price["close"] if price else None, fundamentals, asset.sector) if fundamentals else None
    )

    rows = (
        db.query(NewsArticle).filter(NewsArticle.asset_id == asset.id).order_by(NewsArticle.publish_date.desc()).limit(40).all()
    )
    articles = [
        {
            "headline": a.headline,
            "source": a.source,
            "url": a.url,
            "publish_date": a.publish_date,
            "sentiment_score": a.sentiment_score,
            "summary": a.summary,
        }
        for a in dedupe_rows(rows, 10, about=terms_for_asset(asset))
    ]

    company = {
        "price_stats": _price_stats(prices, insight, fundamentals),
        "name": asset.asset_name,
        "ticker": asset.ticker,
        "sector": asset.sector,
        "industry": getattr(asset, "industry", None),
        "exchange": asset.exchange,
        "currency": asset.currency,
        "description": insight.description,
        "ceo": insight.ceo_name,
        "fundamentals": fundamentals,
    }
    from app.services import market_service

    world = []
    if include_world:
        try:
            market_service.refresh_world_news(db)
        except Exception:  # noqa: BLE001 - world news is optional context
            pass
        world = market_service.latest_world_news(db, prefer="ar" if asset.currency == "SAR" else "en", limit=12)
    context, valid_ids = ai_analyst.build_context(company, statement, ratios, valuation, articles, price, world)

    sources = {"P": {"type": "profile"}}
    if statement:
        sources["F"] = {"type": "financials", "period": statement["period"]}
    if "V" in valid_ids:
        sources["V"] = {"type": "valuation"}
    if "H" in valid_ids:
        sources["H"] = {"type": "price_history"}
    sources.update(market_service.sources_for(world))
    for i, art in enumerate(articles, start=1):
        sources[f"N{i}"] = {
            "type": "news",
            "headline": art["headline"],
            "url": art["url"],
            "source": art["source"],
            "date": art["publish_date"].date().isoformat(),
        }
    return context, valid_ids, sources


def _price_stats(prices, insight: CompanyInsight, fundamentals: dict) -> dict:
    """Plain numbers about the price path for the AI's "why this price" part."""
    if not prices:
        return {}
    from datetime import date, timedelta

    last = prices[0].close_price
    weekly = insight.price_history or []

    def change_since(days: int):
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        older = [p for p in weekly if p["date"] <= cutoff]
        if not older:
            daily_older = [p for p in prices if p.date.isoformat() <= cutoff]
            base = daily_older[0].close_price if daily_older else None
        else:
            base = older[0]["close"]
        return (last - base) / base * 100 if base else None

    year = [p["close"] for p in weekly if p["date"] >= (date.today() - timedelta(days=365)).isoformat()]
    shares = fundamentals.get("shares_outstanding")
    eps = fundamentals.get("eps")
    return {
        "latest_close": last,
        "change_3m_pct": change_since(92),
        "change_1y_pct": change_since(365),
        "change_5y_pct": change_since(1827),
        "high_52w": max(year) if year else None,
        "low_52w": min(year) if year else None,
        "market_cap": last * shares if shares else None,
        "pe_ratio": fundamentals.get("pe_ratio") or (last / eps if eps and eps > 0 else None),
    }
