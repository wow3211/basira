"""Experimental AI advisor (admin-only lab).

The admin asks for an opinion (buy / hold / avoid) on a stock that is already
in the database; the opinion, the price that day and the S&P 500 (SPY) price
that day are stored. Later, every call is scored against the latest stored
price, so the team can see how good (or bad) AI opinions really are.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.advisor_call import AdvisorCall
from app.models.asset import Asset
from app.models.company_insight import CompanyInsight
from app.models.price_record import PriceRecord
from app.models.financial_statement import FinancialStatement
from app.models.news_article import NewsArticle
from app.services import ai_analyst, investor_lenses, sahmk_client, valuation_engine
from app.services.asset_ingestion import resolve_ai_key
from app.services.brief_service import _context

BENCHMARK = "SPY"
HOLD_BAND = 5.0  # a "hold" counts as right when the stock moved less than this vs the market


class AdvisorError(Exception):
    pass


def _asset(db: Session, ticker: str) -> Asset | None:
    return db.query(Asset).filter(Asset.ticker == sahmk_client.canonical_ticker(ticker)).first()


def _last_price(db: Session, asset_id: str):
    return db.query(PriceRecord).filter(PriceRecord.asset_id == asset_id).order_by(PriceRecord.date.desc()).first()


def _benchmark_price(db: Session) -> float | None:
    spy = _asset(db, BENCHMARK)
    row = _last_price(db, spy.id) if spy else None
    return row.close_price if row else None


def lenses_for_asset(db: Session, asset: Asset, insight: CompanyInsight | None, price: float | None) -> dict:
    """The four investor lenses on Basira's stored data for this stock."""
    row = (
        db.query(FinancialStatement).filter(FinancialStatement.asset_id == asset.id)
        .order_by(FinancialStatement.year.desc(), FinancialStatement.quarter.desc()).first()
    )
    statement = None
    if row is not None:
        statement = {k: getattr(row, k) for k in ("revenue", "net_income", "total_debt", "total_equity", "current_assets", "current_liabilities")}
    fundamentals = (insight.fundamentals if insight else None) or {}
    valuation = valuation_engine.assess(price, fundamentals, asset.sector) if fundamentals and price else None
    news = db.query(NewsArticle).filter(NewsArticle.asset_id == asset.id).order_by(NewsArticle.publish_date.desc()).limit(15).all()
    sentiment = [n.sentiment_score for n in news if n.sentiment_score is not None]
    return investor_lenses.compute(
        price, fundamentals, statement, valuation,
        weekly=(insight.price_history if insight else None) or [],
        news_sentiment=sentiment,
        annual_statement=asset.currency == "SAR",
    )


def lenses(db: Session, ticker: str) -> dict:
    asset = _asset(db, ticker)
    if asset is None:
        raise AdvisorError("Open this stock in the analysis page first, so Basira has its data.")
    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    last = _last_price(db, asset.id)
    return {"ticker": asset.ticker, "name": asset.asset_name, "price": last.close_price if last else None,
            **lenses_for_asset(db, asset, insight, last.close_price if last else None)}


def request_call(db: Session, user, ticker: str, horizon_months: int, lang: str) -> AdvisorCall:
    lang = "en" if lang == "en" else "ar"
    if horizon_months not in (3, 6, 12):
        raise AdvisorError("The horizon must be 3, 6 or 12 months.")
    api_key = resolve_ai_key(db)
    if not api_key:
        raise AdvisorError("Add a Claude key in the Admin panel first.")
    asset = _asset(db, ticker)
    if asset is None:
        raise AdvisorError("Open this stock in the analysis page first, so Basira has its data.")
    price = _last_price(db, asset.id)
    if price is None:
        raise AdvisorError("Basira has no price for this stock yet. Refresh it in the analysis page.")
    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    if insight is None:
        insight = CompanyInsight(asset_id=asset.id)
        db.add(insight)
        db.flush()
    context, valid_ids, sources = _context(db, asset, insight)
    lens = lenses_for_asset(db, asset, insight, price.close_price)
    context += "\n\nINVESTOR LENSES (calculated by Basira from the data above):\n" + "\n".join(investor_lenses.context_lines(lens))
    valid_ids = set(valid_ids) | set(investor_lenses.LENS_IDS.values())
    for key, sid in investor_lenses.LENS_IDS.items():
        sources[sid] = {"type": "lens", "lens": key}
    try:
        advice = ai_analyst.generate_advice(api_key, lang, context, valid_ids, horizon_months, model=settings.anthropic_model)
    except ai_analyst.AIError as exc:
        raise AdvisorError(str(exc)) from exc
    call = AdvisorCall(
        user_id=user.id, asset_id=asset.id, ticker=asset.ticker,
        stance=advice["stance"], confidence=advice["confidence"], horizon_months=horizon_months,
        entry_price=price.close_price, entry_date=date.today(), benchmark_entry=_benchmark_price(db),
        detail={**{k: advice[k] for k in ("summary", "reasons", "risks", "change_mind", "lens_views", "model")},
                "lenses": {k: lens[k] for k in ("graham", "buffett", "lynch", "templeton")}, "sources": sources, "lang": lang, "entry_price_date": price.date.isoformat()},
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    return call


def score(call: AdvisorCall, now_price: float | None, now_date: date | None, bench_now: float | None, today: date | None = None) -> dict:
    """Return so far, vs the market, and - once the horizon has passed - whether the call was right."""
    today = today or date.today()
    ret = (now_price / call.entry_price - 1) * 100 if now_price and call.entry_price else None
    bench = (bench_now / call.benchmark_entry - 1) * 100 if bench_now and call.benchmark_entry else None
    excess = ret - bench if ret is not None and bench is not None else None
    due = call.entry_date + timedelta(days=round(call.horizon_months * 30.4))
    verdict = None
    if ret is not None and today >= due:
        edge = excess if excess is not None else ret
        verdict = {
            "buy": edge > 0,
            "avoid": edge < 0,
            "hold": abs(edge) <= HOLD_BAND,
        }[call.stance]
    return {
        "return_pct": ret, "benchmark_pct": bench, "excess_pct": excess,
        "price_now": now_price, "price_date": now_date.isoformat() if now_date else None,
        "due_date": due.isoformat(), "finished": today >= due, "correct": verdict,
    }


def list_calls(db: Session) -> dict:
    calls = db.query(AdvisorCall).order_by(AdvisorCall.created_at.desc()).all()
    bench_now = _benchmark_price(db)
    out = []
    for c in calls:
        last = _last_price(db, c.asset_id)
        s = score(c, last.close_price if last else None, last.date if last else None, bench_now)
        out.append({
            "id": c.id, "ticker": c.ticker, "stance": c.stance, "confidence": c.confidence,
            "horizon_months": c.horizon_months, "entry_price": c.entry_price, "entry_date": c.entry_date.isoformat(),
            "created_at": c.created_at.isoformat(timespec="seconds") if c.created_at else None,
            **c.detail, **s,
        })
    finished = [x for x in out if x["correct"] is not None]
    buys = [x["return_pct"] for x in out if x["stance"] == "buy" and x["return_pct"] is not None]
    summary = {
        "total": len(out),
        "finished": len(finished),
        "correct": sum(1 for x in finished if x["correct"]),
        "hit_rate": (sum(1 for x in finished if x["correct"]) / len(finished) * 100) if finished else None,
        "avg_buy_return": (sum(buys) / len(buys)) if buys else None,
        "benchmark_loaded": bench_now is not None,
    }
    return {"calls": out, "summary": summary}


def delete_call(db: Session, call_id: str) -> bool:
    call = db.get(AdvisorCall, call_id)
    if call is None:
        return False
    db.delete(call)
    db.commit()
    return True
