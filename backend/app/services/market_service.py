"""World news and the daily "what is happening in the world" brief.

World headlines are collected at most every NEWS_TTL_HOURS from free feeds
(news_feed_client.fetch_world_news) and shared by every page: the home-page
market brief and every stock report (which explains how these events touch
that particular company). The market brief itself is cached per language
and rewritten only when newer headlines arrived.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models.market_news import AppCache, MarketNews
from app.services import ai_analyst, news_feed_client, sectors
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

# The home page asks for the brief, the sector news and the watchlist news at
# the same moment; without this, all three would fetch and insert the same
# headlines at once and trip the unique URL constraint. One refresh at a time
# (the app runs as one process); the others wait for it, then read its result.
_refresh_lock = threading.Lock()


def refresh_world_news(db: Session, force: bool = False) -> int:
    # Wait for a refresh already running (up to 30 s), then the freshness
    # check below sees its result and skips; never fetch twice in parallel.
    if not _refresh_lock.acquire(timeout=30):
        return 0
    try:
        return _refresh_world_news(db, force)
    finally:
        _refresh_lock.release()


def _refresh_world_news(db: Session, force: bool = False) -> int:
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
    seen: set[str] = set()
    for item in select_articles(items, limit=80):
        if sectors.off_topic(item["headline"]):
            continue  # sport, entertainment, advice columns: never stored
        url = item["url"][:1000]
        if url in seen or db.query(MarketNews).filter(MarketNews.url == url).first():
            continue
        seen.add(url)
        db.add(
            MarketNews(
                headline=item["headline"][:500],
                source=item["source"][:120],
                url=url,
                publish_date=item["publish_date"],
                language=item.get("language"),
            )
        )
    try:
        db.flush()
    except IntegrityError:  # another server process stored the same headline first
        db.rollback()
    tag_untagged(db)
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
        if sectors.on_topic(_tags(r))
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


def tag_untagged(db: Session, limit: int = 80) -> None:
    """Sector tags for headlines that have none: Claude Haiku when an AI key
    is configured (one batch call), keyword rules otherwise or on failure."""
    rows = (
        db.query(MarketNews).filter(MarketNews.sectors.is_(None)).order_by(MarketNews.publish_date.desc()).limit(limit).all()
    )
    if not rows:
        return
    tags: dict[int, list[str]] = {}
    api_key = resolve_ai_key(db)
    if api_key:
        try:
            tags = ai_analyst.tag_sectors(api_key, [r.headline for r in rows], sectors.SECTOR_KEYS)
        except ai_analyst.AIError:
            tags = {}
    for i, row in enumerate(rows):
        by_keyword = sectors.keyword_sectors(row.headline)
        if tags.get(i):
            row.sectors = tags[i]
        elif i in tags and by_keyword == ["macro"]:
            # The AI found no market angle and no keyword points to a sector.
            row.sectors = [sectors.OFF_TOPIC]
        else:
            row.sectors = by_keyword
    db.commit()


def _tags(row: MarketNews) -> list[str]:
    """Stored sector tags, re-checked against the off-topic rules so that
    headlines saved before those rules existed are hidden too."""
    if sectors.off_topic(row.headline):
        return [sectors.OFF_TOPIC]
    return row.sectors or sectors.keyword_sectors(row.headline)


def _row_out(row: MarketNews) -> dict:
    return {
        "headline": row.headline,
        "source": row.source,
        "url": row.url,
        "publish_date": row.publish_date.isoformat(),
        "language": row.language,
        "sectors": _tags(row),
    }


def news_by_sector(db: Session, sector: str | None, lang: str = "ar", limit: int = 30) -> dict:
    """Latest world headlines, optionally one sector, plus the count per
    sector so the filter chips can show how much news each has."""
    refresh_world_news(db)
    cutoff = datetime.utcnow() - timedelta(days=MAX_AGE_DAYS)
    rows = db.query(MarketNews).filter(MarketNews.publish_date >= cutoff).order_by(MarketNews.publish_date.desc()).limit(200).all()
    items = [i for i in (_row_out(r) for r in rows) if sectors.on_topic(i["sectors"])]
    counts = {key: 0 for key in sectors.SECTOR_KEYS}
    for item in items:
        for key in item["sectors"]:
            if key in counts:
                counts[key] += 1
    if sector and sector in sectors.SECTORS:
        items = [i for i in items if sector in i["sectors"]]
    # Same language first, then newest.
    items.sort(key=lambda i: (i["language"] == lang, i["publish_date"]), reverse=True)
    return {
        "sector": sector if sector in sectors.SECTORS else None,
        "sectors": [
            {"key": key, "label": sectors.label(key, lang), "count": counts[key]} for key in sectors.SECTOR_KEYS if counts[key]
        ],
        "items": items[:limit],
    }


def watchlist_sector_news(db: Session, user, lang: str = "ar", per_sector: int = 4) -> list[dict]:
    """For each sector in the user's watchlist: its stocks and the latest
    world headlines tagged with that sector."""
    from app.models.watchlist import Watchlist

    refresh_world_news(db)
    watchlist = db.query(Watchlist).filter(Watchlist.user_id == user.id).first()
    if watchlist is None or not watchlist.items:
        return []
    groups: dict[str, list[dict]] = {}
    for item in watchlist.items:
        asset = item.asset
        key = sectors.sector_for_asset(asset.sector, getattr(asset, "industry", None))
        groups.setdefault(key, []).append({"ticker": asset.ticker, "name": asset.asset_name})

    cutoff = datetime.utcnow() - timedelta(days=MAX_AGE_DAYS)
    rows = db.query(MarketNews).filter(MarketNews.publish_date >= cutoff).order_by(MarketNews.publish_date.desc()).limit(200).all()
    items = [i for i in (_row_out(r) for r in rows) if sectors.on_topic(i["sectors"])]
    items.sort(key=lambda i: (i["language"] == lang, i["publish_date"]), reverse=True)
    out = []
    for key, stocks in groups.items():
        news = [i for i in items if key in i["sectors"]][:per_sector]
        out.append({"key": key, "label": sectors.label(key, lang), "stocks": stocks, "items": news})
    out.sort(key=lambda g: len(g["items"]), reverse=True)
    return out
