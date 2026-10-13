"""Thin client for the Alpha Vantage REST API (UC04 - Retrieve External Data).

Deliberately just a few plain functions that take an API key and return
already-parsed dicts/lists - no retry/caching cleverness yet, so the mapping
from "what Alpha Vantage returns" to "what our models need" stays easy to
read and to unit-test with a fake ``httpx`` client.
"""

from __future__ import annotations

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


class AlphaVantageError(Exception):
    """Raised for any Alpha Vantage failure: bad symbol, bad key, or the
    free tier's rate limit (5 requests/minute, 25/day) being hit."""


def _throttle() -> None:
    global _last_request_at
    elapsed = time.monotonic() - _last_request_at
    if elapsed < _MIN_SECONDS_BETWEEN_REQUESTS:
        time.sleep(_MIN_SECONDS_BETWEEN_REQUESTS - elapsed)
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
    }


def get_news_sentiment(symbol: str, api_key: str, limit: int = 10) -> list[dict]:
    """UC03 (news-sentiment half) - recent news for `symbol` together with
    Alpha Vantage's own pre-computed sentiment score per article. We
    deliberately don't train/run a separate NLP classifier for this: Alpha
    Vantage's NEWS_SENTIMENT endpoint already scores every article from -1
    (very negative) to +1 (very positive) *specifically for the ticker it's
    about* via `ticker_sentiment_score` (not just the article's overall
    tone), which is exactly the input news_engine.py needs to bucket an
    article as a strength or a risk.
    """
    data = _get(
        {"function": "NEWS_SENTIMENT", "tickers": symbol, "sort": "LATEST", "limit": str(limit)},
        api_key,
    )
    feed = data.get("feed") or []
    articles = []
    for item in feed:
        publish_date = _parse_publish_date(item.get("time_published"))
        if publish_date is None:
            continue
        articles.append(
            {
                "headline": item.get("title") or "(no headline)",
                "source": item.get("source") or "unknown",
                "url": item.get("url") or "",
                "publish_date": publish_date,
                "sentiment_score": _ticker_sentiment_score(item, symbol),
            }
        )
    return articles


def _ticker_sentiment_score(item: dict, symbol: str) -> float | None:
    for entry in item.get("ticker_sentiment") or []:
        if entry.get("ticker") == symbol:
            return _to_float_or_none(entry.get("ticker_sentiment_score"))
    # Our ticker wasn't broken out separately (can happen on some articles) -
    # fall back to the article's overall tone rather than dropping the score.
    return _to_float_or_none(item.get("overall_sentiment_score"))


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
