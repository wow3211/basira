"""SEC EDGAR XBRL client - official, free quarterly figures for US companies.

Uses the "company concept" endpoint (one accounting item for one company):
https://data.sec.gov/api/xbrl/companyconcept/CIK##########/us-gaap/<Tag>.json
No API key is needed, but the SEC asks every client to identify itself with a
User-Agent that contains a contact email (settings.sec_user_agent) and to stay
under 10 requests per second.

Two details matter when turning filings into quarters:
- Cash-flow items in a 10-Q are year-to-date (3, 6 or 9 months), and the
  fourth quarter only exists inside the annual 10-K. A quarter is therefore
  either reported directly (a ~3-month period) or derived as the difference
  of two year-to-date values with the same start date.
- Companies use different tags for the same idea (e.g. Amazon reports its
  capital expenditure as PaymentsToAcquireProductiveAssets), so every metric
  has a list of candidate tags.
"""

from __future__ import annotations

import threading
import time
from datetime import date, datetime

import httpx

from app.config import settings

CONCEPT_URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/{tag}.json"
FILINGS_URL = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik:010d}&type=10-&dateb=&owner=include&count=40"

CONCEPTS: dict[str, list[str]] = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ],
    "ocf": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
    "net_income": [
        "NetIncomeLoss",
        "ProfitLoss",
        "NetIncomeLossAvailableToCommonStockholdersBasic",
    ],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets",
    ],
}

_lock = threading.Lock()
_last_call = 0.0


class SecError(Exception):
    pass


def filings_url(cik: int) -> str:
    return FILINGS_URL.format(cik=cik)


def fetch_concept(cik: int, tag: str) -> list[dict] | None:
    """All USD facts of one tag for one company; None when the company does
    not use that tag."""
    global _last_call
    with _lock:  # stay well under the SEC limit of 10 requests per second
        wait = 0.15 - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
    try:
        response = httpx.get(
            CONCEPT_URL.format(cik=cik, tag=tag),
            headers={"User-Agent": settings.sec_user_agent, "Accept": "application/json"},
            timeout=30.0,
        )
    except httpx.HTTPError as exc:
        raise SecError(f"Couldn't reach SEC EDGAR: {exc}") from exc
    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise SecError(f"SEC EDGAR returned an error ({response.status_code})")
    return (response.json().get("units") or {}).get("USD") or []


def _d(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d").date()


def quarterly(facts: list[dict]) -> dict[str, dict]:
    """Discrete quarterly values from 10-Q / 10-K facts, keyed by the
    quarter's end date: {"2026-09-30": {"start", "end", "val", "derived"}}."""
    best: dict[tuple[str, str], dict] = {}
    for f in facts or []:
        if not f.get("start") or not str(f.get("form", "")).startswith(("10-Q", "10-K")):
            continue
        key = (f["start"], f["end"])
        if key not in best or str(f.get("filed", "")) > str(best[key].get("filed", "")):
            best[key] = f  # the latest filing wins (restated numbers)

    out: dict[str, dict] = {}
    for (start, end), f in best.items():
        if 80 <= (_d(end) - _d(start)).days <= 100:
            out[end] = {"start": start, "end": end, "val": float(f["val"]), "derived": False}

    by_start: dict[str, list[dict]] = {}
    for (start, _end), f in best.items():
        by_start.setdefault(start, []).append(f)
    for start, items in by_start.items():
        items.sort(key=lambda f: f["end"])
        for i, earlier in enumerate(items):
            for later in items[i + 1:]:
                gap = (_d(later["end"]) - _d(earlier["end"])).days
                if 80 <= gap <= 100 and later["end"] not in out:
                    out[later["end"]] = {
                        "start": earlier["end"],
                        "end": later["end"],
                        "val": float(later["val"]) - float(earlier["val"]),
                        "derived": True,
                    }
    return out


def calendar_quarter(end: str) -> str:
    """The calendar quarter a fiscal quarter mostly falls in, e.g. a quarter
    ending 2026-08-31 (Oracle) or 2026-09-27 (Apple) -> "2026Q3"."""
    d = _d(end)
    month, year = d.month, d.year
    if d.day <= 7:  # a quarter ending in the first days of a month belongs to the previous month
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return f"{year}Q{(month - 1) // 3 + 1}"


def metric_series(cik: int, metric: str) -> tuple[str | None, dict[str, dict]]:
    """(tag used, {calendar quarter: value}) for one metric. Tries the
    candidate tags in order and keeps the one with the most recent quarter."""
    chosen_tag, chosen = None, {}
    for tag in CONCEPTS[metric]:
        facts = fetch_concept(cik, tag)
        if not facts:
            continue
        series = {calendar_quarter(q["end"]): q for q in quarterly(facts).values()}
        if series and (not chosen or max(series) > max(chosen)):
            chosen_tag, chosen = tag, series
        if chosen and (date.today() - _d(chosen[max(chosen)]["end"])).days < 150:
            break  # recent enough, no need to try other tags
    return chosen_tag, chosen


TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_ticker_map: dict[str, tuple[int, str]] = {}
_ticker_map_at = 0.0


def ticker_cik(ticker: str) -> tuple[int, str] | None:
    """(CIK, company name) for a US-listed ticker, from the SEC's official
    ticker list (cached for a day). Foreign companies that file 20-F reports
    (e.g. TSMC, Novo Nordisk) have no quarterly 10-Q data here."""
    global _ticker_map_at
    if not _ticker_map or time.monotonic() - _ticker_map_at > 86400:
        try:
            response = httpx.get(TICKERS_URL, headers={"User-Agent": settings.sec_user_agent}, timeout=30.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SecError(f"Couldn't load the SEC ticker list: {exc}") from exc
        _ticker_map.clear()
        for row in response.json().values():
            _ticker_map[str(row["ticker"]).upper()] = (int(row["cik_str"]), str(row["title"]))
        _ticker_map_at = time.monotonic()
    return _ticker_map.get(ticker.upper().replace(".", "-"))
