"""World news and the daily "what is happening in the world" brief.

World headlines are collected at most every NEWS_TTL_HOURS from free feeds
(news_feed_client.fetch_world_news) and shared by every page: the home-page
market brief and every stock report (which explains how these events touch
that particular company). The market brief itself is cached per language
and rewritten only when newer headlines arrived.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.market_news import AppCache, MarketNews
from app.services import ai_analyst, news_feed_client
from app.services.asset_ingestion import resolve_ai_key
from app.services.news_engine import select_articles

NEWS_TTL_HOURS = 6
MAX_AGE_DAYS = 3


def _cache(db: Session, key: str) -> AppCache | None:
    return db.query(AppCache).filter(AppCache.key == key).first()


def _set_cache(db: Session, key: str, value: dict) -> None:
    row = _cache(db, key)
    if row is None:
        row = AppCache(key=key)
        db.add(row)
    row.value = value
    row.updated_at = datetime.utcnow()
    db.commit()


RETRY_MINUTES_WHEN_EMPTY = 10


def refresh_world_news(db: Session, force: bool = False) -> int:
    """Collects world headlines at most every NEWS_TTL_HOURS. If every feed
    failed, it tries again after RETRY_MINUTES_WHEN_EMPTY instead of waiting
    hours. Returns how many headlines were fetched (0 = skipped or failed)."""
    stamp = _cache(db, "world_news_fetched_at")
    if stamp and not force:
        age = datetime.utcnow() - stamp.updated_at
        last_ok = (stamp.value or {}).get("count", 0) > 0
        if (last_ok and age < timedelta(hours=NEWS_TTL_HOURS)) or (not last_ok and age < timedelta(minutes=RETRY_MINUTES_WHEN_EMPTY)):
            return 0
    try:
        items = news_feed_client.fetch_world_news()
    except news_feed_client.NewsFeedError:
        items = []
    for item in select_articles(items, limit=80):
        if db.query(MarketNews).filter(MarketNews.url == item["url"]).first():
            continue
        db.add(
            MarketNews(
                headline=item["headline"][:500],
                source=item["source"][:120],
                url=item["url"][:1000],
                publish_date=item["publish_date"],
                language=item.get("language"),
            )
        )
    # Keep the table small: world news older than a month has no use here.
    db.query(MarketNews).filter(MarketNews.publish_date < datetime.utcnow() - timedelta(days=30)).delete()
    _set_cache(db, "world_news_fetched_at", {"count": len(items)})
    return len(items)


def latest_world_news(db: Session, prefer: str = "en", limit: int = 15) -> list[dict]:
    """Most recent world headlines, deduplicated; `prefer` = language to
    favour (Saudi stocks get Arabic regional news first)."""
    cutoff = datetime.utcnow() - timedelta(days=MAX_AGE_DAYS)
    rows = (
        db.query(MarketNews).filter(MarketNews.publish_date >= cutoff).order_by(MarketNews.publish_date.desc()).limit(120).all()
    )
    items = [
        {"headline": r.headline, "source": r.source, "url": r.url, "publish_date": r.publish_date, "language": r.language}
        for r in rows
    ]
    items = select_articles(items, limit=80)
    items.sort(key=lambda a: (a.get("language") == prefer, a["publish_date"]), reverse=True)
    return items[:limit]


def sources_for(items: list[dict]) -> dict:
    return {
        f"W{i}": {
            "type": "world",
            "headline": it["headline"],
            "url": it["url"],
            "source": it["source"],
            "date": it["publish_date"].date().isoformat(),
        }
        for i, it in enumerate(items, start=1)
    }


def get_market_brief(db: Session, lang: str, force: bool = False) -> dict:
    lang = "en" if lang == "en" else "ar"
    refresh_world_news(db)
    api_key = resolve_ai_key(db)
    headlines = latest_world_news(db, prefer=lang, limit=20)
    if not api_key:
        return {"available": False, "brief": None, "headlines": list(sources_for(headlines[:8]).values())}

    cached_row = _cache(db, f"market_brief:{lang}")
    cached = cached_row.value if cached_row else None
    fetched = _cache(db, "world_news_fetched_at")
    stale = (
        cached is None
        or force
        or (fetched and cached_row.updated_at < fetched.updated_at and datetime.utcnow() - cached_row.updated_at > timedelta(hours=NEWS_TTL_HOURS))
    )
    if not headlines:
        return {"available": True, "brief": cached, "cached": True, "headlines": []}
    if not stale:
        return {"available": True, "brief": cached, "cached": True}
    try:
        brief = ai_analyst.generate_market_brief(api_key, lang, headlines, model=settings.anthropic_model)
    except ai_analyst.AIError as exc:
        return {"available": True, "brief": cached, "cached": bool(cached), "error": str(exc)}
    brief["sources"] = sources_for(headlines)
    _set_cache(db, f"market_brief:{lang}", brief)
    return {"available": True, "brief": brief, "cached": False}
