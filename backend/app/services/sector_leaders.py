"""Top performers: the ten best-performing stocks of each sector (US market).

Universe: a fixed list of about 20 of the largest US companies in each sector
(UNIVERSE below). For each one, the weekly price history (adjusted for splits
and dividends) is loaded from Alpha Vantage, and the change over the chosen
period is calculated from it:
    1m  - since the last weekly close at least 28 days earlier
    3m  - since the last weekly close at least 91 days earlier
    ytd - since the last close of the previous year
    1y  - since the last weekly close at least 365 days earlier
The companies of each sector are then ranked by that change.

Loading ~220 histories takes a few minutes, so it runs as a background job
(one at a time) and the result is kept in app_cache for a day. A request
while the job runs gets the previous result, or the progress if there is
none yet. The job needs a paid Alpha Vantage plan: the free plan allows only
25 requests a day.

This describes past price changes only. It is not a forecast and not a
recommendation.
"""

from __future__ import annotations

import threading
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.services import alpha_vantage_client as av
from app.services import sectors
from app.services.asset_ingestion import IngestionError, _resolve_api_key
from app.services.market_service import _cache, _set_cache

CACHE_KEY = "sector_leaders:v1"
MAX_AGE_HOURS = 24
TOP_N = 10
PERIODS = {"1m": 28, "3m": 91, "ytd": None, "1y": 365}

# sector key -> [(ticker, name)], about 20 large companies per sector
UNIVERSE: dict[str, list[tuple[str, str]]] = {
    "technology": [
        ("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "NVIDIA"), ("AVGO", "Broadcom"), ("ORCL", "Oracle"),
        ("CRM", "Salesforce"), ("AMD", "Advanced Micro Devices"), ("ADBE", "Adobe"), ("CSCO", "Cisco"),
        ("ACN", "Accenture"), ("IBM", "IBM"), ("INTU", "Intuit"), ("TXN", "Texas Instruments"), ("QCOM", "Qualcomm"),
        ("NOW", "ServiceNow"), ("AMAT", "Applied Materials"), ("MU", "Micron"), ("LRCX", "Lam Research"),
        ("KLAC", "KLA"), ("ADI", "Analog Devices"), ("PANW", "Palo Alto Networks"), ("INTC", "Intel"),
        ("PLTR", "Palantir"), ("CRWD", "CrowdStrike"),
    ],
    "financials": [
        ("JPM", "JPMorgan Chase"), ("BAC", "Bank of America"), ("WFC", "Wells Fargo"), ("GS", "Goldman Sachs"),
        ("MS", "Morgan Stanley"), ("C", "Citigroup"), ("SCHW", "Charles Schwab"), ("BLK", "BlackRock"),
        ("AXP", "American Express"), ("SPGI", "S&P Global"), ("V", "Visa"), ("MA", "Mastercard"),
        ("PGR", "Progressive"), ("CB", "Chubb"), ("MMC", "Marsh McLennan"), ("CME", "CME Group"),
        ("ICE", "Intercontinental Exchange"), ("USB", "U.S. Bancorp"), ("PNC", "PNC Financial"),
        ("COF", "Capital One"), ("AON", "Aon"), ("MCO", "Moody's"), ("BK", "BNY Mellon"), ("TRV", "Travelers"),
    ],
    "healthcare": [
        ("LLY", "Eli Lilly"), ("UNH", "UnitedHealth"), ("JNJ", "Johnson & Johnson"), ("ABBV", "AbbVie"),
        ("MRK", "Merck"), ("TMO", "Thermo Fisher"), ("ABT", "Abbott"), ("ISRG", "Intuitive Surgical"),
        ("AMGN", "Amgen"), ("PFE", "Pfizer"), ("DHR", "Danaher"), ("BSX", "Boston Scientific"), ("SYK", "Stryker"),
        ("GILD", "Gilead Sciences"), ("VRTX", "Vertex"), ("MDT", "Medtronic"), ("BMY", "Bristol-Myers Squibb"),
        ("ELV", "Elevance Health"), ("CI", "Cigna"), ("REGN", "Regeneron"), ("ZTS", "Zoetis"), ("CVS", "CVS Health"),
        ("HCA", "HCA Healthcare"), ("MCK", "McKesson"),
    ],
    "consumer": [
        ("AMZN", "Amazon"), ("TSLA", "Tesla"), ("HD", "Home Depot"), ("MCD", "McDonald's"), ("NKE", "Nike"),
        ("LOW", "Lowe's"), ("SBUX", "Starbucks"), ("BKNG", "Booking Holdings"), ("TJX", "TJX"),
        ("CMG", "Chipotle"), ("ORLY", "O'Reilly Automotive"), ("MAR", "Marriott"), ("WMT", "Walmart"),
        ("COST", "Costco"), ("PG", "Procter & Gamble"), ("KO", "Coca-Cola"), ("PEP", "PepsiCo"),
        ("PM", "Philip Morris"), ("MO", "Altria"), ("MDLZ", "Mondelez"), ("CL", "Colgate-Palmolive"),
        ("TGT", "Target"), ("KMB", "Kimberly-Clark"), ("GM", "General Motors"),
    ],
    "industrials": [
        ("GE", "GE Aerospace"), ("CAT", "Caterpillar"), ("RTX", "RTX"), ("HON", "Honeywell"), ("UNP", "Union Pacific"),
        ("BA", "Boeing"), ("LMT", "Lockheed Martin"), ("DE", "Deere"), ("UPS", "UPS"), ("ETN", "Eaton"),
        ("ADP", "ADP"), ("WM", "Waste Management"), ("NOC", "Northrop Grumman"), ("GD", "General Dynamics"),
        ("ITW", "Illinois Tool Works"), ("CSX", "CSX"), ("NSC", "Norfolk Southern"), ("FDX", "FedEx"),
        ("EMR", "Emerson"), ("PH", "Parker-Hannifin"), ("TT", "Trane Technologies"), ("MMM", "3M"),
        ("CTAS", "Cintas"), ("PCAR", "PACCAR"),
    ],
    "energy": [
        ("XOM", "Exxon Mobil"), ("CVX", "Chevron"), ("COP", "ConocoPhillips"), ("EOG", "EOG Resources"),
        ("SLB", "SLB"), ("MPC", "Marathon Petroleum"), ("PSX", "Phillips 66"), ("VLO", "Valero"),
        ("OXY", "Occidental"), ("WMB", "Williams"), ("KMI", "Kinder Morgan"), ("OKE", "ONEOK"),
        ("HAL", "Halliburton"), ("BKR", "Baker Hughes"), ("DVN", "Devon Energy"), ("FANG", "Diamondback Energy"),
        ("TRGP", "Targa Resources"), ("CTRA", "Coterra Energy"), ("EQT", "EQT"), ("APA", "APA"),
    ],
    "materials": [
        ("LIN", "Linde"), ("SHW", "Sherwin-Williams"), ("APD", "Air Products"), ("ECL", "Ecolab"),
        ("FCX", "Freeport-McMoRan"), ("NEM", "Newmont"), ("DOW", "Dow"), ("DD", "DuPont"), ("NUE", "Nucor"),
        ("PPG", "PPG Industries"), ("CTVA", "Corteva"), ("VMC", "Vulcan Materials"), ("MLM", "Martin Marietta"),
        ("IFF", "IFF"), ("ALB", "Albemarle"), ("LYB", "LyondellBasell"), ("STLD", "Steel Dynamics"),
        ("CF", "CF Industries"), ("MOS", "Mosaic"), ("IP", "International Paper"), ("BALL", "Ball"),
    ],
    "real_estate": [
        ("PLD", "Prologis"), ("AMT", "American Tower"), ("EQIX", "Equinix"), ("WELL", "Welltower"),
        ("SPG", "Simon Property"), ("PSA", "Public Storage"), ("O", "Realty Income"), ("CCI", "Crown Castle"),
        ("DLR", "Digital Realty"), ("VICI", "VICI Properties"), ("CBRE", "CBRE Group"), ("EXR", "Extra Space Storage"),
        ("AVB", "AvalonBay"), ("EQR", "Equity Residential"), ("IRM", "Iron Mountain"), ("SBAC", "SBA Communications"),
        ("WY", "Weyerhaeuser"), ("ARE", "Alexandria Real Estate"), ("INVH", "Invitation Homes"),
        ("MAA", "Mid-America Apartment"),
    ],
    "telecom": [
        ("GOOGL", "Alphabet"), ("META", "Meta Platforms"), ("NFLX", "Netflix"), ("TMUS", "T-Mobile US"),
        ("DIS", "Walt Disney"), ("VZ", "Verizon"), ("T", "AT&T"), ("CMCSA", "Comcast"), ("CHTR", "Charter"),
        ("EA", "Electronic Arts"), ("TTWO", "Take-Two Interactive"), ("WBD", "Warner Bros. Discovery"),
        ("OMC", "Omnicom"), ("LYV", "Live Nation"), ("FOXA", "Fox"), ("MTCH", "Match Group"), ("NWSA", "News Corp"),
        ("RBLX", "Roblox"), ("SPOT", "Spotify"), ("PINS", "Pinterest"),
    ],
    "utilities": [
        ("NEE", "NextEra Energy"), ("SO", "Southern Company"), ("DUK", "Duke Energy"), ("CEG", "Constellation Energy"),
        ("SRE", "Sempra"), ("AEP", "American Electric Power"), ("D", "Dominion Energy"), ("EXC", "Exelon"),
        ("XEL", "Xcel Energy"), ("PCG", "PG&E"), ("ED", "Consolidated Edison"), ("PEG", "Public Service Enterprise"),
        ("WEC", "WEC Energy"), ("EIX", "Edison International"), ("ETR", "Entergy"), ("DTE", "DTE Energy"),
        ("AEE", "Ameren"), ("PPL", "PPL"), ("FE", "FirstEnergy"), ("CNP", "CenterPoint Energy"), ("VST", "Vistra"),
    ],
}

_job_lock = threading.Lock()
_progress: dict = {"running": False, "done": 0, "total": 0, "error": None}


def universe_size() -> int:
    return sum(len(v) for v in UNIVERSE.values())


# ----------------------------------------------------------------- calculation
def _parse(d: str) -> date:
    return datetime.strptime(d[:10], "%Y-%m-%d").date()


def period_returns(points: list[dict]) -> dict:
    """{period: % change} from weekly points (newest first, {date, close})."""
    pts = sorted(((_parse(p["date"]), float(p["close"])) for p in points if p.get("close")), reverse=True)
    if len(pts) < 2:
        return {}
    last_day, last = pts[0]
    out = {}
    for key, days in PERIODS.items():
        if days is None:
            base = next((c for d, c in pts if d.year < last_day.year), None)
        else:
            cutoff = last_day - timedelta(days=days)
            base = next((c for d, c in pts if d <= cutoff), None)
        out[key] = round((last / base - 1) * 100, 2) if base else None
    return out


def summarise(points: list[dict]) -> dict | None:
    pts = sorted(points, key=lambda p: p["date"], reverse=True)
    if not pts:
        return None
    return {"price": float(pts[0]["close"]), "price_date": str(pts[0]["date"])[:10], "returns": period_returns(pts)}


def rank(data: dict, period: str, lang: str = "ar") -> list[dict]:
    """Top TOP_N per sector for `period`, with the sector average."""
    period = period if period in PERIODS else "1y"
    out = []
    for key, members in UNIVERSE.items():
        rows = []
        for ticker, name in members:
            item = (data.get("stocks") or {}).get(ticker)
            change = ((item or {}).get("returns") or {}).get(period)
            if change is None:
                continue
            rows.append({"ticker": ticker, "name": name, "change_pct": change,
                         "price": item["price"], "price_date": item["price_date"]})
        rows.sort(key=lambda r: r["change_pct"], reverse=True)
        avg = round(sum(r["change_pct"] for r in rows) / len(rows), 2) if rows else None
        out.append({"key": key, "label": sectors.label(key, lang), "covered": len(rows), "universe": len(members),
                    "average_pct": avg, "items": [{"rank": i + 1, **r} for i, r in enumerate(rows[:TOP_N])]})
    return out


# ----------------------------------------------------------------- the background job
def build(db: Session) -> dict:
    """Loads the weekly history of every company in UNIVERSE and stores the
    result. Runs in the background thread; can be called directly in tests."""
    api_key = _resolve_api_key(db, settings.alpha_vantage_api_key)
    tickers = [t for members in UNIVERSE.values() for t, _ in members]
    _progress.update(running=True, done=0, total=len(tickers), error=None)
    stocks, missing = {}, []
    for ticker in tickers:
        try:
            item = summarise(av.get_weekly_history(ticker, api_key))
        except av.AlphaVantageError:
            item = None
        if item:
            stocks[ticker] = item
        else:
            missing.append(ticker)
        _progress["done"] += 1
    result = {"built_at": datetime.utcnow().isoformat(timespec="seconds") + "Z", "stocks": stocks, "missing": missing,
              "source": "Alpha Vantage"}
    _set_cache(db, CACHE_KEY, result)
    return result


def _session_factory():
    from app.database import SessionLocal

    return SessionLocal()


def _run() -> None:
    db = _session_factory()
    try:
        build(db)
    except (IngestionError, Exception) as exc:  # noqa: BLE001 - reported to the page, never crashes the server
        _progress["error"] = str(exc)
    finally:
        _progress["running"] = False
        db.close()
        _job_lock.release()


def start_build() -> bool:
    """Starts the background job unless one is already running."""
    if not _job_lock.acquire(blocking=False):
        return False
    _progress.update(running=True, done=0, total=universe_size(), error=None)
    threading.Thread(target=_run, name="sector-leaders", daemon=True).start()
    return True


def get_leaders(db: Session, period: str = "1y", lang: str = "ar", force: bool = False) -> dict:
    row = _cache(db, CACHE_KEY)
    data = row.value if row else None
    stale = data is None or force or (datetime.utcnow() - row.updated_at > timedelta(hours=MAX_AGE_HOURS))
    premium = bool(settings.alpha_vantage_premium)
    if stale and premium:
        start_build()
    status = "ready" if data else ("building" if _progress["running"] else ("needs_premium" if not premium else "error"))
    return {
        "status": status,
        "refreshing": bool(_progress["running"]),
        "progress": {"done": _progress["done"], "total": _progress["total"]} if _progress["running"] else None,
        "error": _progress["error"],
        "period": period if period in PERIODS else "1y",
        "built_at": (data or {}).get("built_at"),
        "source": (data or {}).get("source"),
        "universe": universe_size(),
        "covered": len((data or {}).get("stocks") or {}),
        "sectors": rank(data, period, lang) if data else [],
    }


def reset() -> None:
    """Used by the tests."""
    _progress.update(running=False, done=0, total=0, error=None)
    if _job_lock.locked():
        try:
            _job_lock.release()
        except RuntimeError:
            pass
