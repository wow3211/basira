"""Sector study: compares a group of companies on official quarterly figures
(revenue, operating cash flow, capital expenditure, free cash flow) for the
latest calendar quarter against the same quarter a year earlier, then lets
the AI explain the numbers in the style of an analysis thread on X.

All numbers are calculated here, in code, from SEC filings; the AI only
explains them and must cite the company (or TOTAL) each point is based on.
"""

from __future__ import annotations

import logging
import re
import threading
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.market_news import AppCache
from app.services import ai_analyst, sec_client
from app.services.asset_ingestion import resolve_ai_key

log = logging.getLogger("basira.study")

DATA_TTL_HOURS = 12
DATA_VERSION = 2  # v2: net income, any sector, custom picks

# Each group: a sector key (same taxonomy as the news filters), a title, the
# companies (core=True: counted in the total) and its focus: "cash" groups
# compare cash flow and capital spending; "profit" groups (banks, insurers,
# REITs, where capex and operating cash flow say little) compare net income.
def _m(ticker, name, core=True, cik=None):
    return {"ticker": ticker, "name": name, "core": core, **({"cik": cik} if cik else {})}


GROUPS: dict[str, dict] = {
    "ai_giants": {"sector": "technology", "focus": "cash",
                  "title": {"ar": "عمالقة التقنية وسباق الذكاء الاصطناعي", "en": "Big Tech and the AI spending race"},
                  "members": [_m("AMZN", "Amazon", cik=1018724), _m("MSFT", "Microsoft", cik=789019),
                              _m("GOOGL", "Alphabet (Google)", cik=1652044), _m("META", "Meta", cik=1326801),
                              _m("ORCL", "Oracle", False, 1341439), _m("AAPL", "Apple", False, 320193)]},
    "chips": {"sector": "technology", "focus": "cash",
              "title": {"ar": "شركات الرقائق وأشباه الموصلات", "en": "Chipmakers"},
              "members": [_m("NVDA", "NVIDIA"), _m("AMD", "AMD"), _m("AVGO", "Broadcom"), _m("QCOM", "Qualcomm"),
                          _m("INTC", "Intel"), _m("MU", "Micron")]},
    "energy": {"sector": "energy", "focus": "cash",
               "title": {"ar": "شركات النفط والطاقة الأمريكية", "en": "US oil and energy"},
               "members": [_m("XOM", "Exxon Mobil"), _m("CVX", "Chevron"), _m("COP", "ConocoPhillips"),
                           _m("EOG", "EOG Resources"), _m("SLB", "SLB"), _m("OXY", "Occidental")]},
    "banks": {"sector": "financials", "focus": "profit",
              "title": {"ar": "البنوك الأمريكية الكبرى", "en": "Big US banks"},
              "members": [_m("JPM", "JPMorgan Chase"), _m("BAC", "Bank of America"), _m("WFC", "Wells Fargo"),
                          _m("C", "Citigroup"), _m("GS", "Goldman Sachs"), _m("MS", "Morgan Stanley")]},
    "pharma": {"sector": "healthcare", "focus": "cash",
               "title": {"ar": "شركات الأدوية", "en": "Drugmakers"},
               "members": [_m("LLY", "Eli Lilly"), _m("JNJ", "Johnson & Johnson"), _m("MRK", "Merck"),
                           _m("ABBV", "AbbVie"), _m("PFE", "Pfizer"), _m("BMY", "Bristol-Myers Squibb")]},
    "health_insurers": {"sector": "healthcare", "focus": "profit",
                        "title": {"ar": "شركات التأمين الصحي", "en": "Health insurers"},
                        "members": [_m("UNH", "UnitedHealth"), _m("ELV", "Elevance Health"), _m("CI", "Cigna"),
                                    _m("HUM", "Humana"), _m("CNC", "Centene"), _m("MOH", "Molina Healthcare")]},
    "consumer": {"sector": "consumer", "focus": "cash",
                 "title": {"ar": "التجزئة والسلع الاستهلاكية", "en": "Retail and consumer staples"},
                 "members": [_m("WMT", "Walmart"), _m("COST", "Costco"), _m("PG", "Procter & Gamble"),
                             _m("KO", "Coca-Cola"), _m("PEP", "PepsiCo"), _m("MCD", "McDonald's")]},
    "industrials": {"sector": "industrials", "focus": "cash",
                    "title": {"ar": "الصناعة والطيران والنقل", "en": "Industrials, aerospace and transport"},
                    "members": [_m("GE", "GE Aerospace"), _m("CAT", "Caterpillar"), _m("HON", "Honeywell"),
                                _m("UPS", "UPS"), _m("BA", "Boeing"), _m("LMT", "Lockheed Martin")]},
    "materials": {"sector": "materials", "focus": "cash",
                  "title": {"ar": "المواد والتعدين", "en": "Materials and mining"},
                  "members": [_m("LIN", "Linde"), _m("FCX", "Freeport-McMoRan"), _m("NEM", "Newmont"),
                              _m("NUE", "Nucor"), _m("DOW", "Dow"), _m("SHW", "Sherwin-Williams")]},
    "real_estate": {"sector": "real_estate", "focus": "profit",
                    "title": {"ar": "صناديق العقار (REITs)", "en": "Real estate (REITs)"},
                    "members": [_m("PLD", "Prologis"), _m("AMT", "American Tower"), _m("EQIX", "Equinix"),
                                _m("O", "Realty Income"), _m("SPG", "Simon Property"), _m("PSA", "Public Storage")]},
    "telecom_media": {"sector": "telecom", "focus": "cash",
                      "title": {"ar": "الاتصالات والإعلام", "en": "Telecom and media"},
                      "members": [_m("T", "AT&T"), _m("VZ", "Verizon"), _m("TMUS", "T-Mobile US"),
                                  _m("CMCSA", "Comcast"), _m("DIS", "Disney"), _m("NFLX", "Netflix")]},
    "utilities": {"sector": "utilities", "focus": "cash",
                  "title": {"ar": "شركات الكهرباء والمرافق", "en": "Utilities"},
                  "members": [_m("NEE", "NextEra Energy"), _m("DUK", "Duke Energy"), _m("SO", "Southern Co"),
                              _m("D", "Dominion Energy"), _m("AEP", "American Electric Power"), _m("EXC", "Exelon")]},
}

CUSTOM_PREFIX = "custom:"
TICKER_RE = re.compile(r"^[A-Z][A-Z.\-]{0,6}$")
METRICS = ("revenue", "net_income", "ocf", "capex")

_lock = threading.Lock()


def custom_key(tickers: list[str]) -> str:
    """Validated key for a user's own pick of 2 to 6 US tickers."""
    clean = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    if not 2 <= len(clean) <= 6 or not all(TICKER_RE.match(t) for t in clean):
        raise ValueError("Choose 2 to 6 US ticker symbols, e.g. AAPL, NVDA.")
    return CUSTOM_PREFIX + ",".join(clean)


def group_def(key: str) -> dict:
    if key in GROUPS:
        return GROUPS[key]
    if key.startswith(CUSTOM_PREFIX):
        tickers = key[len(CUSTOM_PREFIX):].split(",")
        return {"sector": None, "focus": "cash", "custom": True,
                "title": {"ar": "مقارنة الأسهم اللي اخترتها", "en": "Your own comparison"},
                "members": [_m(t, t) for t in tickers]}
    raise KeyError(key)


def list_groups(lang: str) -> list[dict]:
    from app.services.sectors import label
    return [{"key": k, "sector": g["sector"], "sector_label": label(g["sector"], lang), "title": g["title"][lang],
             "focus": g["focus"], "tickers": [m["ticker"] for m in g["members"]]} for k, g in GROUPS.items()]


def _prev_year(q: str) -> str:
    return f"{int(q[:4]) - 1}{q[4:]}"


def _growth(now, before):
    if now is None or before in (None, 0):
        return None
    return (now - before) / abs(before) * 100


def _ratio(a, b):
    return a / b * 100 if a is not None and b else None


def _sum(rows, key):
    vals = [r[key] for r in rows]
    return sum(vals) if vals and all(v is not None for v in vals) else None


def compute(group_key: str, series: dict[str, dict[str, dict]], group: dict | None = None) -> dict:
    """Pure calculation. `series`: ticker -> metric -> {calendar quarter: {"val", "end"}} (+ "_name", "_cik").
    The group quarter is the latest one that most core companies have filed (with its year-ago quarter);
    a company that has not filed it yet is shown at its own latest quarter, outside the total."""
    group = group or group_def(group_key)
    required = ("revenue", "net_income") if group["focus"] == "profit" else ("revenue", "ocf")

    def has(t, q):
        s = series.get(t, {})
        return all(q in s.get(k, {}) for k in required)

    def ok(t, q):
        return has(t, q) and has(t, _prev_year(q))

    members = [m for m in group["members"] if any(series.get(m["ticker"], {}).get(k) for k in required)]
    missing = [m["ticker"] for m in group["members"] if m not in members]
    core = [m for m in members if m["core"]] or members
    if not core:
        raise sec_client.SecError("SEC EDGAR has no quarterly filings for these companies.")
    need = max(1, -(-len(core) * 2 // 3))  # at least two thirds of the core companies
    quarters = sorted({q for m in core for q in series[m["ticker"]].get(required[0], {})}, reverse=True)
    quarter = next((q for q in quarters if sum(ok(m["ticker"], q) for m in core) >= need), None)
    if quarter is None:
        raise sec_client.SecError("The SEC data does not yet cover the same quarter for these companies.")

    rows = []
    for m in members:
        t, s = m["ticker"], series[m["ticker"]]
        own = quarter if ok(t, quarter) else next((q for q in sorted(s.get(required[0], {}), reverse=True)
                                                   if q <= quarter and ok(t, q)), None)
        if own is None:
            missing.append(t)
            continue
        p = _prev_year(own)
        v = {k: (s.get(k, {}).get(own) or {}).get("val") for k in METRICS}
        b = {k: (s.get(k, {}).get(p) or {}).get("val") for k in METRICS}
        fcf = v["ocf"] - v["capex"] if v["ocf"] is not None and v["capex"] is not None else None
        fcf_prev = b["ocf"] - b["capex"] if b["ocf"] is not None and b["capex"] is not None else None
        cik = m.get("cik") or s.get("_cik")
        rows.append({
            "ticker": t, "name": s.get("_name") or m["name"], "core": m["core"],
            "in_total": m in core and own == quarter, "quarter": own,
            "period_end": s[required[0]][own]["end"],
            **{k: v[k] for k in METRICS}, **{k + "_prev": b[k] for k in METRICS},
            **{k + "_growth": _growth(v[k], b[k]) for k in METRICS},
            "fcf": fcf, "fcf_prev": fcf_prev,
            "net_margin": _ratio(v["net_income"], v["revenue"]),
            "capex_to_revenue": _ratio(v["capex"], v["revenue"]),
            "capex_to_ocf": _ratio(v["capex"], v["ocf"]),
            "filings_url": sec_client.filings_url(cik) if cik else None,
        })

    in_total = [r for r in rows if r["in_total"]]
    totals = {k: _sum(in_total, k) for k in (*METRICS, "fcf")}
    prevs = {k + "_prev": _sum(in_total, k + "_prev") for k in (*METRICS, "fcf")}
    combined = {
        "members": [r["ticker"] for r in in_total], **totals, **prevs,
        **{k + "_growth": _growth(totals[k], prevs[k + "_prev"]) for k in METRICS},
        "net_margin": _ratio(totals["net_income"], totals["revenue"]),
        "capex_to_revenue": _ratio(totals["capex"], totals["revenue"]),
    }
    return {
        "group": group_key, "sector": group["sector"], "focus": group["focus"], "title": group["title"],
        "quarter": quarter, "prev_quarter": _prev_year(quarter),
        "companies": rows, "combined": combined, "missing": list(dict.fromkeys(missing)),
        "fetched_at": datetime.utcnow().isoformat(timespec="seconds"),
        "source": "SEC EDGAR (10-Q / 10-K filings)",
        "version": DATA_VERSION,
    }


def fetch_series(group_key: str, group: dict | None = None) -> dict[str, dict[str, dict]]:
    group = group or group_def(group_key)
    out = {}
    for m in group["members"]:
        cik, name = m.get("cik"), None
        if cik is None:
            found = sec_client.ticker_cik(m["ticker"])
            if found is None:
                continue  # not a US 10-Q filer: reported as missing
            cik, name = found
        s = {metric: sec_client.metric_series(cik, metric)[1] for metric in METRICS}
        s["_cik"], s["_name"] = cik, (name.title() if name and m["name"] == m["ticker"] else None)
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
    fresh = (row is not None and datetime.utcnow() - row.updated_at < timedelta(hours=DATA_TTL_HOURS)
             and row.value.get("version") == DATA_VERSION)
    if fresh and not force:
        return row.value
    with _lock:
        row = _cache(db, key)
        if (row is not None and not force and row.value.get("version") == DATA_VERSION
                and datetime.utcnow() - row.updated_at < timedelta(hours=DATA_TTL_HOURS)):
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
    for r in data["companies"]:
        if not r.get("filings_url"):
            src[r["ticker"]].pop("url", None)
    return src


def get_study(db: Session, group_key: str, lang: str, force: bool = False, refresh_data: bool = False) -> dict:
    """`force` rewrites the AI thread; `refresh_data` (admins) also re-reads SEC now."""
    group_def(group_key)  # KeyError for an unknown group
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
