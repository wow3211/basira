"""Records which stocks users look up and builds the admin search report.

Logging must never break a page, so every write is wrapped and failures are
only logged. Counting rules: a user opening the same stock again within
REPEAT_MINUTES counts once (reloads and refreshes are not new interest).
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.search_event import SearchEvent
from app.models.watchlist import WatchlistItem

log = logging.getLogger("basira.search_log")

REPEAT_MINUTES = 30
LOOKUPS = ("view", "fetch")


def log_lookup(db: Session, user, ticker: str, kind: str = "view") -> None:
    try:
        since = datetime.utcnow() - timedelta(minutes=REPEAT_MINUTES)
        recent = (
            db.query(SearchEvent.id)
            .filter(SearchEvent.user_id == user.id, SearchEvent.ticker == ticker,
                    SearchEvent.kind.in_(LOOKUPS), SearchEvent.created_at >= since)
            .first()
        )
        if recent is None:
            db.add(SearchEvent(user_id=user.id, kind=kind, ticker=ticker, found=True))
            db.commit()
    except Exception as exc:  # noqa: BLE001 - the report is optional, the page is not
        db.rollback()
        log.warning("search log failed: %s", exc)


def log_query(db: Session, user, query: str, found: bool, ticker: str | None = None) -> None:
    try:
        db.add(SearchEvent(user_id=user.id, kind="query", query=query.strip()[:120], ticker=ticker, found=found))
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        log.warning("search log failed: %s", exc)


def _market(ticker: str) -> str:
    return "saudi" if ticker.endswith(".SR") else "us"


def report(db: Session, days: int = 30, now: datetime | None = None) -> dict:
    now = now or datetime.utcnow()
    start = now - timedelta(days=days)
    prev_start = start - timedelta(days=days)
    rows = db.query(SearchEvent).filter(SearchEvent.created_at >= prev_start).all()
    current = [r for r in rows if r.created_at >= start]
    previous = [r for r in rows if r.created_at < start]
    lookups = [r for r in current if r.kind in LOOKUPS and r.ticker]
    prev_lookups = sum(1 for r in previous if r.kind in LOOKUPS and r.ticker)

    names = {a.ticker: a.asset_name for a in db.query(Asset.ticker, Asset.asset_name).all()}
    by_ticker: dict[str, dict] = defaultdict(lambda: {"count": 0, "users": set(), "last": None, "new": 0})
    for r in lookups:
        t = by_ticker[r.ticker]
        t["count"] += 1
        t["users"].add(r.user_id)
        t["new"] += r.kind == "fetch"
        t["last"] = max(t["last"], r.created_at) if t["last"] else r.created_at
    top = sorted(by_ticker.items(), key=lambda kv: (-kv[1]["count"], -len(kv[1]["users"]), kv[0]))[:15]

    per_day = Counter(r.created_at.date() for r in lookups)
    daily = [{"date": (start.date() + timedelta(days=i + 1)).isoformat(), "count": per_day.get(start.date() + timedelta(days=i + 1), 0)}
             for i in range(days)]

    markets = Counter(_market(r.ticker) for r in lookups)
    misses = Counter(r.query.lower() for r in current if r.kind == "query" and not r.found and r.query)
    queries = [r for r in current if r.kind == "query"]

    watched = Counter(
        t for (t,) in db.query(Asset.ticker).join(WatchlistItem, WatchlistItem.asset_id == Asset.id).all()
    )

    return {
        "days": days,
        "from": start.date().isoformat(),
        "to": now.date().isoformat(),
        "totals": {
            "lookups": len(lookups),
            "lookups_prev": prev_lookups,
            "change_pct": ((len(lookups) - prev_lookups) / prev_lookups * 100) if prev_lookups else None,
            "stocks": len(by_ticker),
            "users": len({r.user_id for r in lookups if r.user_id}),
            "queries": len(queries),
            "not_found": sum(1 for r in queries if not r.found),
        },
        "top_stocks": [
            {"ticker": k, "name": names.get(k, k), "market": _market(k), "count": v["count"],
             "users": len(v["users"]), "first_time_fetches": v["new"], "last": v["last"].isoformat(timespec="minutes")}
            for k, v in top
        ],
        "daily": daily,
        "markets": {"us": markets.get("us", 0), "saudi": markets.get("saudi", 0)},
        "not_found": [{"query": q, "count": c} for q, c in misses.most_common(10)],
        "most_watched": [{"ticker": t, "name": names.get(t, t), "count": c} for t, c in watched.most_common(10)],
    }
