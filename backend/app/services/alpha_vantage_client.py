"""Thin client for the Alpha Vantage REST API (UC04 - Retrieve External Data).

Deliberately just a few plain functions that take an API key and return
already-parsed dicts/lists - no retry/caching cleverness yet, so the mapping
from "what Alpha Vantage returns" to "what our models need" stays easy to
read and to unit-test with a fake ``httpx`` client.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime

import httpx

BASE_URL = "https://www.alphavantage.co/query"

# The free tier throttles at roughly 1 request/second (on top of the
# 25/day cap). A single ingest_asset() call makes 4 requests in a row
# (overview, daily prices, income statement, balance sheet), so without
# this pacing they land in the same second and Alpha Vantage returns its
# "please spread out your requests" rate-limit response instead of data.
_MIN_SECONDS_BETWEEN_REQUESTS = 1.2
_last_request_at = 0.0
_throttle_lock = threading.Lock()  # the top-performers job runs in a background thread


class AlphaVantageError(Exception):
    """Raised for any Alpha Vantage failure: bad symbol, bad key, or the
    free tier's rate limit (5 requests/minute, 25/day) being hit."""


# Paid plans start at 75 requests/minute, so the gap can be shorter.
_PREMIUM_SECONDS_BETWEEN_REQUESTS = 0.85


def _throttle() -> None:
    global _last_request_at
    from app.config import settings

    gap = _PREMIUM_SECONDS_BETWEEN_REQUESTS if settings.alpha_vantage_premium else _MIN_SECONDS_BETWEEN_REQUESTS
    with _throttle_lock:
        elapsed = time.monotonic() - _last_request_at
        if elapsed < gap:
            time.sleep(gap - elapsed)
        _last_request_at = time.monotonic()


def _get(params: dict, api_key: str) -> dict:
    _throttle()
    response = httpx.get(BASE_URL, params={**params, "apikey": api_key}, timeout=15.0)
    response.raise_for_status()
    data = response.json()

    # Alpha Vantage returns HTTP 200 even for errors - the failure is only
    # visible in the JSON body, under one of these keys depending on the
    # kind of failure.
    if "Error Message" in data:
        raise AlphaVantageError(data["Error Message"])
    if "Note" in data:
        raise AlphaVantageError("Alpha Vantage rate limit reached - try again in a minute.")
    if "Information" in data:
        raise AlphaVantageError(data["Information"])
    return data


def ping(api_key: str) -> bool:
    """Lightweight check used by UC10's "validate this API key" flow - looks
    up a well-known symbol and just checks the response isn't an error."""
    try:
        data = _get({"function": "OVERVIEW", "symbol": "AAPL"}, api_key)
    except AlphaVantageError:
        return False
    return bool(data.get("Symbol"))


def get_company_overview(symbol: str, api_key: str) -> dict:
    """Returns company profile fields used to populate Asset/Stock."""
    data = _get({"function": "OVERVIEW", "symbol": symbol}, api_key)
    if not data.get("Symbol"):
        raise AlphaVantageError(f"No company overview found for '{symbol}' - check the ticker is correct.")
    return {
        "ticker": data["Symbol"],
        "asset_name": data.get("Name") or symbol,
        "sector": data.get("Sector") or None,
        "exchange": data.get("Exchange") or None,
        "industry": data.get("Industry") or None,
        "shares_outstanding": _to_int(data.get("SharesOutstanding")),
        # Extra fundamentals for the fair-value engine and the AI brief. All
        # optional: Alpha Vantage reports "None"/"-" for missing values.
        "description": data.get("Description") or None,
        "eps": _to_float_or_none(data.get("EPS")),
        "book_value_per_share": _to_float_or_none(data.get("BookValue")),
        "analyst_target_price": _to_float_or_none(data.get("AnalystTargetPrice")),
        "pe_ratio": _to_float_or_none(data.get("PERatio")),
        "dividend_per_share": _to_float_or_none(data.get("DividendPerShare")),
        "revenue_ttm": _to_float_or_none(data.get("RevenueTTM")),
        "revenue_growth_yoy": _to_float_or_none(data.get("QuarterlyRevenueGrowthYOY")),
        "earnings_growth_yoy": _to_float_or_none(data.get("QuarterlyEarningsGrowthYOY")),
    }


def get_daily_prices(symbol: str, api_key: str, limit: int = 30) -> list[dict]:
    """Returns the most recent ``limit`` daily OHLCV records, newest first."""
    data = _get(
        {"function": "TIME_SERIES_DAILY", "symbol": symbol, "outputsize": "compact"},
        api_key,
    )
    series = data.get("Time Series (Daily)")
    if not series:
        raise AlphaVantageError(f"No price data found for '{symbol}'.")

    records = []
    for date_str, values in sorted(series.items(), reverse=True)[:limit]:
        records.append(
            {
                "date": date_str,
                "open_price": float(values["1. open"]),
                "high_price": float(values["2. high"]),
                "low_price": float(values["3. low"]),
                "close_price": float(values["4. close"]),
                "volume": int(values["5. volume"]),
            }
        )
    return records


def get_quote(symbol: str, api_key: str, entitlement: str | None = None) -> dict:
    """Latest quote (GLOBAL_QUOTE). Without `entitlement` it is the close of
    the last trading day; with "delayed" or "realtime" (paid plans, after the
    data entitlement is activated) it is a 15-minute delayed or live price."""
    params = {"function": "GLOBAL_QUOTE", "symbol": symbol}
    if entitlement:
        params["entitlement"] = entitlement
    data = _get(params, api_key)
    # The block is named "Global Quote", with a suffix on some entitled responses.
    block = next((v for k, v in data.items() if k.lower().startswith("global quote") and isinstance(v, dict)), None)
    price = _to_float_or_none((block or {}).get("05. price"))
    if not block or price is None:
        raise AlphaVantageError(f"No quote returned for '{symbol}'.")
    change_pct = (block.get("10. change percent") or "").replace("%", "").strip()
    return {
        "price": price,
        "open": _to_float_or_none(block.get("02. open")),
        "high": _to_float_or_none(block.get("03. high")),
        "low": _to_float_or_none(block.get("04. low")),
        "volume": _to_int(block.get("06. volume")),
        "latest_trading_day": block.get("07. latest trading day"),
        "previous_close": _to_float_or_none(block.get("08. previous close")),
        "change": _to_float_or_none(block.get("09. change")),
        "change_pct": _to_float_or_none(change_pct),
    }


def get_weekly_history(symbol: str, api_key: str) -> list[dict]:
    """Weekly closes for the long-range chart (25+ years, free tier), newest
    first. Uses the *adjusted* close so stock splits (e.g. NVIDIA's 10-for-1
    in 2024) don't show up as fake crashes."""
    data = _get({"function": "TIME_SERIES_WEEKLY_ADJUSTED", "symbol": symbol}, api_key)
    series_key = next((k for k in data if "Time Series" in k), None)
    series = data.get(series_key) if series_key else None
    if not series:
        raise AlphaVantageError(f"No weekly history for '{symbol}'.")
    points = []
    for date_str, values in sorted(series.items(), reverse=True):
        close = _to_float_or_none(values.get("5. adjusted close")) or _to_float_or_none(values.get("4. close"))
        if close is not None:
            points.append({"date": date_str, "close": round(close, 4)})
    return points


def get_latest_quarterly_financials(symbol: str, api_key: str) -> dict | None:
    """Combines the most recent quarter from INCOME_STATEMENT and
    BALANCE_SHEET into the fields FinancialStatement needs. Returns None if
    Alpha Vantage has no statement data for this symbol (e.g. some ETFs)."""
    income_data = _get({"function": "INCOME_STATEMENT", "symbol": symbol}, api_key)
    balance_data = _get({"function": "BALANCE_SHEET", "symbol": symbol}, api_key)

    income_reports = income_data.get("quarterlyReports") or []
    balance_reports = balance_data.get("quarterlyReports") or []
    if not income_reports or not balance_reports:
        return None

    income = income_reports[0]
    balance = balance_reports[0]
    fiscal_date = income.get("fiscalDateEnding", balance.get("fiscalDateEnding"))
    if not fiscal_date:
        return None

    year, month, _ = fiscal_date.split("-")
    quarter = (int(month) - 1) // 3 + 1

    return {
        "year": int(year),
        "quarter": quarter,
        "revenue": _to_float(income.get("totalRevenue")),
        "net_income": _to_float(income.get("netIncome")),
        "total_debt": _to_float(balance.get("totalLiabilities")),
        "total_equity": _to_float(balance.get("totalShareholderEquity")),
        "current_assets": _to_float(balance.get("totalCurrentAssets")),
        "current_liabilities": _to_float(balance.get("totalCurrentLiabilities")),
        # Not FinancialStatement columns - used by the fair-value engine
        # (cash and interest-bearing debt turn enterprise value into equity value).
        "cash": _to_float_or_none(balance.get("cashAndShortTermInvestments"))
        or _to_float_or_none(balance.get("cashAndCashEquivalentsAtCarryingValue")),
        "interest_bearing_debt": _interest_bearing_debt(balance),
        # Same quarter one year earlier - for "this year vs last year" comparisons.
        "year_ago": _year_ago(income_reports),
    }


def _year_ago(reports: list[dict]) -> dict | None:
    if len(reports) < 5:
        return None
    old = reports[4]
    date_str = old.get("fiscalDateEnding") or ""
    if len(date_str) < 7:
        return None
    quarter = (int(date_str[5:7]) - 1) // 3 + 1
    return {
        "period": f"Q{quarter} {date_str[:4]}",
        "revenue": _to_float_or_none(old.get("totalRevenue")),
        "net_income": _to_float_or_none(old.get("netIncome")),
    }


def _interest_bearing_debt(balance: dict) -> float | None:
    total = _to_float_or_none(balance.get("shortLongTermDebtTotal"))
    if total is not None:
        return total
    parts = [
        _to_float_or_none(balance.get("longTermDebt")),
        _to_float_or_none(balance.get("shortTermDebt")),
    ]
    parts = [p for p in parts if p is not None]
    return sum(parts) if parts else None


def get_cash_flow_history(symbol: str, api_key: str, years: int = 4) -> list[dict]:
    """Annual free cash flow (operating cash flow minus capital expenditure),
    newest first - the input for the DCF method in valuation_engine.py."""
    data = _get({"function": "CASH_FLOW", "symbol": symbol}, api_key)
    history = []
    for report in (data.get("annualReports") or [])[:years]:
        ocf = _to_float_or_none(report.get("operatingCashflow"))
        capex = _to_float_or_none(report.get("capitalExpenditures"))
        if ocf is None:
            continue
        history.append(
            {
                "year": (report.get("fiscalDateEnding") or "")[:4],
                "operating_cash_flow": ocf,
                "capex": abs(capex) if capex is not None else 0.0,
                "free_cash_flow": ocf - (abs(capex) if capex is not None else 0.0),
            }
        )
    return history


# Articles whose relevance to the ticker is below this are mostly market
# round-ups or stories about other companies that mention this one in
# passing (e.g. "Meta, NVIDIA and Microsoft" lists) - noise, not insight.
MIN_RELEVANCE = 0.50


def get_news_sentiment(symbol: str, api_key: str, limit: int = 10) -> list[dict]:
    """UC03 (news-sentiment half) - recent news for `symbol` with Alpha
    Vantage's pre-computed, ticker-specific sentiment (-1..+1).

    Quality filtering (news_engine.select_articles does the rest):
    - ask for a wider window (50) and keep only articles that are actually
      *about* this company (ticker relevance >= MIN_RELEVANCE);
    - use the score for this ticker, never the article's overall tone, so a
      positive piece about a competitor isn't counted for us;
    - keep the provider's short summary, which the AI brief reads.
    """
    data = _get(
        {"function": "NEWS_SENTIMENT", "tickers": symbol, "sort": "LATEST", "limit": "50"},
        api_key,
    )
    feed = data.get("feed") or []
    articles = []
    for item in feed:
        publish_date = _parse_publish_date(item.get("time_published"))
        if publish_date is None or not item.get("url"):
            continue
        score, relevance = _ticker_sentiment(item, symbol)
        if relevance is not None and relevance < MIN_RELEVANCE:
            continue
        articles.append(
            {
                "headline": (item.get("title") or "(no headline)").strip(),
                "source": item.get("source") or "unknown",
                "url": item["url"],
                "publish_date": publish_date,
                "sentiment_score": score,
                "relevance_score": relevance,
                "summary": (item.get("summary") or "").strip()[:1000] or None,
                "language": "en",
            }
        )
    return articles


def _ticker_sentiment(item: dict, symbol: str) -> tuple[float | None, float | None]:
    """(sentiment, relevance) for this ticker. If the article doesn't break
    our ticker out at all we can't tell how relevant it is - keep it but
    leave it unscored rather than borrowing the overall tone."""
    for entry in item.get("ticker_sentiment") or []:
        if (entry.get("ticker") or "").upper() == symbol.upper():
            return (
                _to_float_or_none(entry.get("ticker_sentiment_score")),
                _to_float_or_none(entry.get("relevance_score")),
            )
    return None, None


def _parse_publish_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        # Alpha Vantage's own format, e.g. "20260115T093000".
        return datetime.strptime(value, "%Y%m%dT%H%M%S")
    except ValueError:
        return None


def _to_float_or_none(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _to_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def search_symbols(query: str, api_key: str, limit: int = 6) -> list[dict]:
    """Free-text company/ticker search (SYMBOL_SEARCH) - used when our own
    curated list in symbol_lookup.py has no match. US-listed equities/ETFs
    only, so the rest of the pipeline (which assumes US tickers) still works."""
    data = _get({"function": "SYMBOL_SEARCH", "keywords": query}, api_key)
    results = []
    for match in data.get("bestMatches", []):
        symbol = match.get("1. symbol", "")
        region = match.get("4. region", "")
        asset_type = match.get("3. type", "")
        if not symbol or region != "United States" or "." in symbol:
            continue
        if asset_type not in ("Equity", "ETF"):
            continue
        results.append({"ticker": symbol, "name": match.get("2. name", symbol)})
        if len(results) >= limit:
            break
    return results
