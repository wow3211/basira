"""Sector study: compares a group of companies on official quarterly figures
(revenue, operating cash flow, capital expenditure, free cash flow) for the
latest calendar quarter against the same quarter a year earlier, then lets
the AI explain the numbers in the style of an analysis thread on X.

All numbers are calculated here, in code, from SEC filings; the AI only
explains them and must cite the company (or TOTAL) each point is based on.
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.market_news import AppCache
from app.services import ai_analyst, sec_client
from app.services.asset_ingestion import resolve_ai_key

log = logging.getLogger("basira.study")

DATA_TTL_HOURS = 12

# core=True: counted in the combined total; the others are shown for comparison.
GROUPS: dict[str, dict] = {
    "ai_giants": {
        "title": {"ar": "عمالقة التقنية وسباق الذكاء الاصطناعي", "en": "Big Tech and the AI spending race"},
        "members": [
            {"ticker": "AMZN", "name": "Amazon", "cik": 1018724, "core": True},
            {"ticker": "MSFT", "name": "Microsoft", "cik": 789019, "core": True},
            {"ticker": "GOOGL", "name": "Alphabet (Google)", "cik": 1652044, "core": True},
            {"ticker": "META", "name": "Meta", "cik": 1326801, "core": True},
            {"ticker": "ORCL", "name": "Oracle", "cik": 1341439, "core": False},
            {"ticker": "AAPL", "name": "Apple", "cik": 320193, "core": False},
        ],
    },
}

_lock = threading.Lock()


def _prev_year(q: str) -> str:
    return f"{int(q[:4]) - 1}{q[4:]}"


def _growth(now, before):
    if now is None or before in (None, 0):
        return None
    return (now - before) / abs(before) * 100


def _ratio(a, b):
    return a / b * 100 if a is not None and b else None


def compute(group_key: str, series: dict[str, dict[str, dict]]) -> dict:
    """Pure calculation. `series`: ticker -> metric -> {calendar quarter: {"val", "end", ...}}."""
    group = GROUPS[group_key]
    core = [m for m in group["members"] if m["core"]]

    def has(m, q):
        s = series.get(m["ticker"], {})
        return all(q in s.get(k, {}) for k in ("revenue", "ocf", "capex"))

    quarters = sorted({q for m in core for q in series.get(m["ticker"], {}).get("ocf", {})}, reverse=True)
    quarter = next((q for q in quarters if all(has(m, q) and has(m, _prev_year(q)) for m in core)), None)
    if quarter is None:
        raise sec_client.SecError("The SEC data does not yet cover the same quarter for all companies.")
    prev = _prev_year(quarter)

    rows = []
    for m in group["members"]:
        s = series.get(m["ticker"], {})
        # each company at the latest quarter it has reported up to the group quarter
        own = quarter if has(m, quarter) else next((q for q in sorted(s.get("ocf", {}), reverse=True)
                                                     if q <= quarter and has(m, q) and has(m, _prev_year(q))), None)
        if own is None:
            continue
        p = _prev_year(own)
        v = {k: s[k][own]["val"] for k in ("revenue", "ocf", "capex")}
        b = {k: s[k][p]["val"] if p in s.get(k, {}) else None for k in ("revenue", "ocf", "capex")}
        fcf = v["ocf"] - v["capex"]
        fcf_prev = b["ocf"] - b["capex"] if b["ocf"] is not None and b["capex"] is not None else None
        rows.append({
            "ticker": m["ticker"], "name": m["name"], "core": m["core"], "quarter": own,
            "period_end": s["ocf"][own]["end"],
            "revenue": v["revenue"], "revenue_prev": b["revenue"], "revenue_growth": _growth(v["revenue"], b["revenue"]),
            "ocf": v["ocf"], "ocf_prev": b["ocf"], "ocf_growth": _growth(v["ocf"], b["ocf"]),
            "capex": v["capex"], "capex_prev": b["capex"], "capex_growth": _growth(v["capex"], b["capex"]),
            "fcf": fcf, "fcf_prev": fcf_prev,
            "capex_to_revenue": _ratio(v["capex"], v["revenue"]),
            "capex_to_ocf": _ratio(v["capex"], v["ocf"]),
            "filings_url": sec_client.filings_url(m["cik"]),
            "tags": {k: s.get("_tags", {}).get(k) for k in ("revenue", "ocf", "capex")},
        })

    core_rows = [r for r in rows if r["core"] and r["quarter"] == quarter]
    total = {k: sum(r[k] for r in core_rows) for k in ("revenue", "ocf", "capex", "fcf")}
    total_prev = {k: sum(r[k + "_prev"] for r in core_rows) for k in ("revenue", "ocf", "capex", "fcf")}
    combined = {
        "members": [r["ticker"] for r in core_rows],
        **total,
        **{k + "_prev": v for k, v in total_prev.items()},
        "revenue_growth": _growth(total["revenue"], total_prev["revenue"]),
        "ocf_growth": _growth(total["ocf"], total_prev["ocf"]),
        "capex_growth": _growth(total["capex"], total_prev["capex"]),
        "capex_to_revenue": _ratio(total["capex"], total["revenue"]),
    }
    return {
        "group": group_key,
        "title": group["title"],
        "quarter": quarter,
        "prev_quarter": prev,
        "companies": rows,
        "combined": combined,
        "fetched_at": datetime.utcnow().isoformat(timespec="seconds"),
        "source": "SEC EDGAR (10-Q / 10-K filings)",
    }


def fetch_series(group_key: str) -> dict[str, dict[str, dict]]:
    out = {}
    for m in GROUPS[group_key]["members"]:
        s, tags = {}, {}
        for metric in ("revenue", "ocf", "capex"):
            tags[metric], s[metric] = sec_client.metric_series(m["cik"], metric)
        s["_tags"] = tags
        out[m["ticker"]] = s
    return out


def _cache(db: Session, key: str) -> AppCache | None:
    return db.query(AppCache).filter(AppCache.key == key).first()


def _save(db: Session, key: str, value: dict) -> None:
    row = _cache(db, key)
    if row is None:
        row = AppCache(key=key)
        db.add(row)
    row.value = value
    row.updated_at = datetime.utcnow()
    db.commit()


def get_data(db: Session, group_key: str, force: bool = False) -> dict:
    """Cached study numbers; rebuilt from SEC at most every DATA_TTL_HOURS
    (new filings arrive a few times a quarter)."""
    key = f"study_data:{group_key}"
    row = _cache(db, key)
    fresh = row is not None and datetime.utcnow() - row.updated_at < timedelta(hours=DATA_TTL_HOURS)
    if fresh and not force:
        return row.value
    with _lock:
        row = _cache(db, key)
        if row is not None and not force and datetime.utcnow() - row.updated_at < timedelta(hours=DATA_TTL_HOURS):
            return row.value
        try:
            data = compute(group_key, fetch_series(group_key))
        except sec_client.SecError as exc:
            log.warning("sector study %s: %s", group_key, exc)
            if row is not None:
                return {**row.value, "stale": True}
            raise
        _save(db, key, data)
        return data


def sources_for(data: dict) -> dict:
    src = {r["ticker"]: {"type": "sec", "label": r["ticker"], "url": r["filings_url"], "title": f"{r['name']} - SEC filings"}
           for r in data["companies"]}
    src["TOTAL"] = {"type": "sec", "label": "Σ", "title": "Combined: " + ", ".join(data["combined"]["members"])}
    return src


def get_study(db: Session, group_key: str, lang: str, force: bool = False, refresh_data: bool = False) -> dict:
    """`force` rewrites the AI thread; `refresh_data` (admins) also re-reads SEC now."""
    if group_key not in GROUPS:
        raise KeyError(group_key)
    lang = "en" if lang == "en" else "ar"
    try:
        data = get_data(db, group_key, force=refresh_data)
    except sec_client.SecError as exc:
        return {"data": None, "brief": None, "available": False, "error": str(exc)}

    api_key = resolve_ai_key(db)
    if not api_key:
        return {"data": data, "brief": None, "available": False}

    bkey = f"study_brief:{group_key}:{lang}"
    row = _cache(db, bkey)
    if row is not None and not force and row.value.get("data_stamp") == data["fetched_at"]:
        return {"data": data, "brief": row.value, "available": True, "cached": True}
    try:
        brief = ai_analyst.generate_sector_study(api_key, lang, data, model=settings.anthropic_model)
    except ai_analyst.AIError as exc:
        return {"data": data, "brief": row.value if row else None, "available": True, "error": str(exc)}
    brief["data_stamp"] = data["fetched_at"]
    brief["sources"] = sources_for(data)
    _save(db, bkey, brief)
    return {"data": data, "brief": brief, "available": True, "cached": False}
