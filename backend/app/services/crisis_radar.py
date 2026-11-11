"""Crisis radar: which companies a current crisis can hurt and which can
benefit, and how similar companies behaved in comparable past crises.

- The current events come only from the world headlines Basira already
  collects (W1..Wn); the AI groups them into crises, explains the chain of
  effects (e.g. Red Sea attacks -> tanker rates up -> Bahri benefits) and
  picks companies only from Basira's own list of known stocks.
- The past behaviour is not written by the AI: it is calculated from the
  weekly price history stored for each stock (drop after the start of a past
  crisis and how many weeks it took to get back).
Educational only: the user sees exposures and history, and decides himself.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.asset import Asset
from app.models.company_insight import CompanyInsight
from app.models.market_news import AppCache
from app.services import ai_analyst, sahmk_client
from app.services.asset_ingestion import resolve_ai_key
from app.models.market_news import MarketNews
from app.services.market_service import MAX_AGE_DAYS, _cache, _set_cache, latest_world_news, refresh_world_news, sources_for
from app.services.news_engine import select_articles
from app.services import sectors as sector_rules
from app.services.sectors import SECTOR_KEYS, label as sector_label
from app.services.symbol_lookup import _COMPANIES

UNIVERSE: dict[str, str] = {t: name for t, name, _ in _COMPANIES}

# Well-documented market shocks; the date is the last normal week before the shock.
PAST_CRISES: list[dict] = [
    {"id": "oil_2014", "ar": "انهيار أسعار النفط 2014", "en": "2014 oil price collapse", "start": "2014-06-20"},
    {"id": "covid_2020", "ar": "جائحة كورونا 2020", "en": "COVID-19 crash 2020", "start": "2020-02-19"},
    {"id": "rates_2022", "ar": "رفع الفائدة الأمريكية 2022", "en": "2022 US rate hikes", "start": "2022-01-03"},
    {"id": "ukraine_2022", "ar": "الحرب الروسية الأوكرانية 2022", "en": "Russia-Ukraine war 2022", "start": "2022-02-23"},
    {"id": "svb_2023", "ar": "أزمة البنوك الأمريكية (SVB) 2023", "en": "US bank crisis (SVB) 2023", "start": "2023-03-08"},
    {"id": "redsea_2023", "ar": "هجمات البحر الأحمر 2023", "en": "Red Sea shipping attacks 2023", "start": "2023-11-17"},
]
PAST_BY_ID = {c["id"]: c for c in PAST_CRISES}


def _d(text) -> date:
    return text if isinstance(text, date) else datetime.strptime(str(text)[:10], "%Y-%m-%d").date()


def past_behaviour(points: list[dict], start: str) -> dict | None:
    """From weekly closes [{"date", "close"}]: the change 1 month after the
    start, the deepest drop within 6 months, the change after 1 year, and
    the weeks until the price came back to its pre-crisis level."""
    pts = sorted(((_d(p["date"]), float(p["close"])) for p in points or [] if p.get("close")), key=lambda x: x[0])
    s = _d(start)
    before = [c for d, c in pts if d <= s]
    after = [(d, c) for d, c in pts if s < d <= s + timedelta(days=3 * 365)]
    if not before or len(after) < 8:
        return None
    base = before[-1]

    def at(days):
        later = [c for d, c in after if d >= s + timedelta(days=days)]
        return (later[0] / base - 1) * 100 if later else None

    window = [(d, c) for d, c in after if d <= s + timedelta(days=183)]
    low_d, low_c = min(window, key=lambda x: x[1])
    recovered = next((d for d, c in after if d > low_d and c >= base), None)
    peak_change = max(c for _, c in window) / base * 100 - 100
    return {
        "change_1m": at(28),
        "max_drop": (low_c / base - 1) * 100 if low_c < base else 0.0,
        "max_rise_6m": peak_change,
        "change_1y": at(365),
        "weeks_to_recover": ((recovered - s).days // 7) if recovered and low_c < base else (0 if low_c >= base else None),
    }


def _history_for(db: Session, ticker: str, crisis_id: str | None) -> tuple[bool, dict | None]:
    asset = db.query(Asset).filter(Asset.ticker == sahmk_client.canonical_ticker(ticker)).first()
    if asset is None:
        return False, None
    if not crisis_id or crisis_id not in PAST_BY_ID:
        return True, None
    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first()
    if insight is None or not insight.price_history:
        return True, None
    return True, past_behaviour(insight.price_history, PAST_BY_ID[crisis_id]["start"])


def _enrich(db: Session, radar: dict, lang: str) -> dict:
    events = []
    for ev in radar.get("events", []):
        past = PAST_BY_ID.get(ev.get("similar_past"))
        out = {**ev, "similar_past_label": past[lang] if past else None, "similar_past_start": past["start"] if past else None}
        for side in ("hurt", "benefit"):
            rows = []
            for c in ev.get(side, []):
                in_db, hist = _history_for(db, c["ticker"], ev.get("similar_past"))
                rows.append({**c, "name": UNIVERSE.get(c["ticker"], c["ticker"]), "loaded": in_db, "history": hist})
            out[side] = rows
        events.append(out)
    return {**radar, "events": events}


RADAR_VERSION = 2  # v2: sectors on every crisis and company
PER_SECTOR = 4
MAX_HEADLINES = 45


def balanced_headlines(db: Session, prefer: str) -> list[dict]:
    """The newest headlines plus a few for every sector, so a crisis that only
    touches one industry (a drug-price law, a mining strike) is not crowded
    out by the biggest story of the day."""
    cutoff = datetime.utcnow() - timedelta(days=MAX_AGE_DAYS)
    rows = db.query(MarketNews).filter(MarketNews.publish_date >= cutoff).order_by(MarketNews.publish_date.desc()).limit(300).all()
    items = [{"headline": r.headline, "source": r.source, "url": r.url, "publish_date": r.publish_date,
              "language": r.language, "sectors": r.sectors or []} for r in rows
             if not sector_rules.off_topic(r.headline)]
    items = select_articles(items, limit=200)
    items.sort(key=lambda a: (a.get("language") == prefer, a["publish_date"]), reverse=True)
    chosen, seen = [], set()

    def take(item):
        if item["url"] not in seen and len(chosen) < MAX_HEADLINES:
            seen.add(item["url"])
            chosen.append(item)

    for item in items[:15]:
        take(item)
    for key in SECTOR_KEYS:
        for item in [i for i in items if key in i["sectors"]][:PER_SECTOR]:
            take(item)
    chosen.sort(key=lambda a: a["publish_date"], reverse=True)
    return chosen


def get_radar(db: Session, lang: str, force: bool = False) -> dict:
    lang = "en" if lang == "en" else "ar"
    refresh_world_news(db)
    api_key = resolve_ai_key(db)
    if not api_key:
        return {"available": False, "radar": None, "past_crises": PAST_CRISES}
    headlines = balanced_headlines(db, lang) or latest_world_news(db, prefer=lang, limit=25)
    key = f"crisis_radar:{lang}"
    row = _cache(db, key)
    fetched = _cache(db, "world_news_fetched_at")
    stamp = fetched.updated_at.isoformat(timespec="seconds") if fetched else ""
    radar = row.value if row else None
    stale = radar is None or force or radar.get("news_stamp") != stamp or radar.get("version") != RADAR_VERSION
    if stale and headlines:
        try:
            radar = ai_analyst.generate_crisis_radar(api_key, lang, headlines, UNIVERSE, PAST_CRISES, model=settings.anthropic_model)
            radar["sources"] = sources_for(headlines)
            radar["news_stamp"] = stamp
            radar["version"] = RADAR_VERSION
            _set_cache(db, key, radar)
        except ai_analyst.AIError as exc:
            if radar is None:
                return {"available": True, "radar": None, "error": str(exc), "past_crises": PAST_CRISES}
    if radar is None:
        return {"available": True, "radar": None, "past_crises": PAST_CRISES}
    enriched = _enrich(db, radar, lang)
    counts = {k: 0 for k in SECTOR_KEYS}
    for ev in enriched["events"]:
        for k in ev.get("sectors", []):
            counts[k] = counts.get(k, 0) + 1
    sectors = [{"key": k, "label": sector_label(k, lang), "count": counts[k]} for k in SECTOR_KEYS]
    return {"available": True, "radar": enriched, "sectors": sectors, "past_crises": PAST_CRISES}
