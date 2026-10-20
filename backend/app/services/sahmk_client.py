"""Thin client for the Sahmk API (Saudi Exchange / Tadawul market data),
used for Saudi tickers the same way alpha_vantage_client.py is used for US
ones. Docs: https://sahmk.sa/developers/docs

What each plan returns matters here (checked against Sahmk's published
pricing): Free = delayed quotes + basic company info only; Starter adds daily
history, fundamentals and annual financial statements. Calls the key's plan
doesn't allow come back as HTTP 403 PLAN_LIMIT - raised here as
SahmkPlanError so ingestion can carry on with whatever the plan does allow.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import httpx

BASE_URL = "https://api.sahmk.sa/api/v1"

_SAUDI_CODE = re.compile(r"^(\d{4})(?:\.SR)?$", re.IGNORECASE)


class SahmkError(Exception):
    """Any Sahmk failure - bad key, unknown symbol, rate limit, provider down."""


class SahmkPlanError(SahmkError):
    """The key is valid but its plan doesn't include this data."""


def parse_saudi_ticker(ticker: str) -> str | None:
    """'2222', '2222.SR' -> '2222'; anything else (e.g. 'AAPL') -> None."""
    match = _SAUDI_CODE.match(ticker.strip())
    return match.group(1) if match else None


def canonical_ticker(ticker: str) -> str:
    """The form we store/display: Saudi codes as '2222.SR', others upper-cased."""
    code = parse_saudi_ticker(ticker)
    return f"{code}.SR" if code else ticker.strip().upper()


def _get(path: str, api_key: str, params: dict | None = None) -> dict:
    try:
        response = httpx.get(
            f"{BASE_URL}{path}",
            params=params,
            headers={"X-API-Key": api_key},
            timeout=15.0,
        )
    except httpx.HTTPError as exc:
        raise SahmkError(f"Couldn't reach Sahmk: {exc}") from exc

    if response.status_code == 403:
        raise SahmkPlanError("Your Sahmk plan doesn't include this data.")
    if response.status_code in (401,):
        raise SahmkError("Sahmk rejected the API key - check it in the Admin panel.")
    if response.status_code == 404:
        raise SahmkError("Sahmk doesn't know this Saudi symbol - check the code (e.g. 2222).")
    if response.status_code == 429:
        raise SahmkError("Sahmk rate limit reached - try again in a minute.")
    if response.status_code >= 400:
        raise SahmkError(f"Sahmk returned an error ({response.status_code}).")
    return response.json()


def ping(api_key: str) -> bool:
    """Key check for UC10: the market summary endpoint is available on Free."""
    try:
        _get("/market/summary/", api_key)
    except SahmkError:
        return False
    return True


def get_quote(code: str, api_key: str) -> dict:
    return _get(f"/quote/{code}/", api_key)


def get_company(code: str, api_key: str) -> dict:
    return _get(f"/company/{code}/", api_key)


def get_daily_history(code: str, api_key: str, days: int = 45) -> list[dict]:
    """Daily OHLCV bars, newest first. Starter plan or above."""
    data = _get(
        f"/historical/{code}/",
        api_key,
        {"interval": "1d", "from": (date.today() - timedelta(days=days)).isoformat(), "limit": 100},
    )
    bars = []
    for bar in data.get("data", []):
        if bar.get("close") is None:
            continue
        bars.append(
            {
                "date": bar["date"][:10],
                "open_price": float(bar.get("open") or bar["close"]),
                "high_price": float(bar.get("high") or bar["close"]),
                "low_price": float(bar.get("low") or bar["close"]),
                "close_price": float(bar["close"]),
                "volume": int(bar.get("volume") or 0),
            }
        )
    bars.sort(key=lambda b: b["date"], reverse=True)
    return bars


def get_long_history(code: str, api_key: str, years: int = 5) -> list[dict]:
    """Weekly closes for the long-range chart, newest first. Tries Sahmk's
    weekly interval first and falls back to daily bars thinned to one per
    week; plan-limited or unsupported requests raise SahmkError."""
    start = (date.today() - timedelta(days=365 * years)).isoformat()
    for interval, limit in (("1w", 300), ("1d", 1500)):
        try:
            data = _get(f"/historical/{code}/", api_key, {"interval": interval, "from": start, "limit": limit})
        except SahmkPlanError:
            raise
        except SahmkError:
            continue
        bars = [
            {"date": b["date"][:10], "close": float(b["close"])}
            for b in data.get("data", [])
            if b.get("close") is not None and b.get("date")
        ]
        if not bars:
            continue
        bars.sort(key=lambda b: b["date"], reverse=True)
        if interval == "1d":
            weekly, seen = [], set()
            for b in bars:  # keep the last trading day of each ISO week
                week = date.fromisoformat(b["date"]).isocalendar()[:2]
                if week not in seen:
                    seen.add(week)
                    weekly.append(b)
            bars = weekly
        return bars
    raise SahmkError("No long-range history available.")


def get_latest_financials(code: str, api_key: str) -> dict | None:
    """Latest *annual* statement mapped onto our FinancialStatement fields.

    Annual is requested explicitly because Starter plans only allow annual
    (an 'auto'/quarterly request is a 403). Sahmk doesn't report current
    assets/liabilities, so those stay None and the ratio engine skips the
    Current Ratio for Saudi stocks; total_debt falls back to total liabilities
    when the provider has no separate debt figure."""
    data = _get(
        f"/financials/{code}/",
        api_key,
        {"type": "all", "period": "annual", "history": "3y", "limit": 4},
    )
    incomes = data.get("income_statements") or []
    balances = {b.get("report_date"): b for b in (data.get("balance_sheets") or [])}
    for income in sorted(incomes, key=lambda r: r.get("report_date") or "", reverse=True):
        balance = balances.get(income.get("report_date"))
        if not balance or income.get("total_revenue") is None or income.get("net_income") is None:
            continue
        equity = balance.get("stockholders_equity")
        debt = balance.get("total_debt")
        if debt is None:
            debt = balance.get("total_liabilities")
        if equity is None or debt is None:
            continue
        report_date = income["report_date"]
        return {
            "year": int(income.get("fiscal_year") or report_date[:4]),
            "quarter": 4,  # annual statement = full fiscal year
            "revenue": float(income["total_revenue"]),
            "net_income": float(income["net_income"]),
            "total_debt": float(debt),
            "total_equity": float(equity),
            "current_assets": None,
            "current_liabilities": None,
            # Extra inputs for the fair-value engine, read when Sahmk provides
            # them (field names vary by plan, so every one is optional).
            "cash": _first_number(balance, "cash_and_cash_equivalents", "cash_and_equivalents", "cash"),
            "interest_bearing_debt": _first_number(balance, "total_debt"),
            "cash_flow_history": _cash_flow_history(data),
            "year_ago": _previous_year(incomes, report_date),
        }
    return None


def _previous_year(incomes: list[dict], latest_date: str) -> dict | None:
    older = sorted((r for r in incomes if (r.get("report_date") or "") < latest_date), key=lambda r: r.get("report_date") or "", reverse=True)
    if not older:
        return None
    row = older[0]
    return {
        "period": f"FY{row.get('fiscal_year') or (row.get('report_date') or '')[:4]}",
        "revenue": _first_number(row, "total_revenue"),
        "net_income": _first_number(row, "net_income"),
    }


def _first_number(row: dict, *keys: str) -> float | None:
    for key in keys:
        value = row.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return None


def _cash_flow_history(data: dict) -> list[dict]:
    rows = data.get("cash_flows") or data.get("cash_flow_statements") or data.get("cash_flow") or []
    history = []
    for row in sorted(rows, key=lambda r: r.get("report_date") or "", reverse=True)[:4]:
        fcf = _first_number(row, "free_cash_flow")
        if fcf is None:
            ocf = _first_number(row, "operating_cash_flow", "net_cash_from_operating_activities")
            capex = _first_number(row, "capital_expenditure", "capital_expenditures")
            if ocf is None:
                continue
            fcf = ocf - abs(capex or 0.0)
        history.append({"year": (row.get("report_date") or "")[:4], "free_cash_flow": fcf})
    return history
