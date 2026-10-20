"""Fair value ("intrinsic value") from the company's own financials.

The market price reflects expectations; analyst *target prices* often bake in
the company's own goals and optimistic growth. To show what the business is
worth on the numbers it has already produced, we use three textbook methods,
each built only from reported figures, and show the result as a range:

1. Graham Number     sqrt(22.5 x EPS x book value per share)
                     Benjamin Graham's ceiling for a defensive investor
                     (P/E 15 x P/B 1.5). Needs positive earnings and equity.
2. Earnings Power    EPS / discount rate
   Value (EPV)       What today's earnings are worth if they never grow -
                     a deliberately conservative floor.
3. Discounted        Free cash flow (operating cash flow - capex), averaged
   Cash Flow (DCF)   over the last years, grown for 5 years at the company's
                     own historical rate (capped 0-12%), fading to 2.5% for
                     ever after; discounted at 10%; plus cash minus debt;
                     divided by shares. Skipped for banks/insurers, whose
                     cash flows don't work this way.

Everything here is a pure function (no DB, no network) so it is easy to test
and the numbers on screen can be reproduced by hand.
"""

from __future__ import annotations

import math

DISCOUNT_RATE = 0.10
TERMINAL_GROWTH = 0.025
FORECAST_YEARS = 5
MAX_GROWTH = 0.12
DEFAULT_GROWTH = 0.03

_FINANCIAL_SECTOR_WORDS = ("financ", "bank", "insur", "مصارف", "بنوك", "تأمين")


def graham_number(eps: float | None, bvps: float | None) -> dict:
    method = {"key": "graham", "value": None, "inputs": {"eps": eps, "book_value_per_share": bvps}}
    if eps is None or bvps is None:
        method["skipped"] = "missing_data"
    elif eps <= 0 or bvps <= 0:
        method["skipped"] = "negative_earnings_or_equity"
    else:
        method["value"] = math.sqrt(22.5 * eps * bvps)
    return method


def earnings_power_value(eps: float | None, rate: float = DISCOUNT_RATE) -> dict:
    method = {"key": "epv", "value": None, "inputs": {"eps": eps, "discount_rate": rate}}
    if eps is None:
        method["skipped"] = "missing_data"
    elif eps <= 0:
        method["skipped"] = "negative_earnings"
    else:
        method["value"] = eps / rate
    return method


def historical_growth(fcf_history: list[float]) -> float:
    """CAGR between the oldest and newest positive FCF (newest first list),
    clamped to [0, MAX_GROWTH]; DEFAULT_GROWTH when it can't be measured."""
    values = [v for v in fcf_history if v is not None]
    if len(values) < 3 or values[0] <= 0 or values[-1] <= 0:
        return DEFAULT_GROWTH
    years = len(values) - 1
    cagr = (values[0] / values[-1]) ** (1 / years) - 1
    return max(0.0, min(MAX_GROWTH, cagr))


def discounted_cash_flow(
    fcf_history: list[float] | None,
    cash: float | None,
    debt: float | None,
    shares: float | None,
    sector: str | None = None,
    rate: float = DISCOUNT_RATE,
) -> dict:
    method = {"key": "dcf", "value": None, "inputs": {}}
    if sector and any(w in sector.lower() for w in _FINANCIAL_SECTOR_WORDS):
        method["skipped"] = "financial_company"
        return method
    values = [v for v in (fcf_history or []) if v is not None]
    if not values or not shares:
        method["skipped"] = "missing_data"
        return method
    base = sum(values[:3]) / len(values[:3])  # smooth one unusual year
    if base <= 0:
        method["skipped"] = "negative_cash_flow"
        return method

    growth = historical_growth(values)
    present_value = 0.0
    flow = base
    for year in range(1, FORECAST_YEARS + 1):
        # Growth fades linearly from the historical rate to the terminal rate.
        g = growth + (TERMINAL_GROWTH - growth) * (year - 1) / (FORECAST_YEARS - 1)
        flow *= 1 + g
        present_value += flow / (1 + rate) ** year
    terminal = flow * (1 + TERMINAL_GROWTH) / (rate - TERMINAL_GROWTH)
    present_value += terminal / (1 + rate) ** FORECAST_YEARS

    equity = present_value + (cash or 0.0) - (debt or 0.0)
    method["inputs"] = {
        "base_free_cash_flow": base,
        "growth_rate": growth,
        "terminal_growth": TERMINAL_GROWTH,
        "discount_rate": rate,
        "cash": cash,
        "debt": debt,
        "shares": shares,
    }
    if equity <= 0:
        method["skipped"] = "debt_exceeds_value"
        return method
    method["value"] = equity / shares
    return method


def assess(
    price: float | None,
    fundamentals: dict,
    sector: str | None = None,
) -> dict | None:
    """Runs the three methods and compares the result to the price and to
    the analysts' target. Returns None when no method could be computed."""
    eps = fundamentals.get("eps")
    bvps = fundamentals.get("book_value_per_share")
    shares = fundamentals.get("shares_outstanding")
    fcf = [row.get("free_cash_flow") for row in fundamentals.get("cash_flow_history") or []]

    methods = [
        graham_number(eps, bvps),
        earnings_power_value(eps),
        discounted_cash_flow(fcf, fundamentals.get("cash"), fundamentals.get("interest_bearing_debt"), shares, sector),
    ]
    values = sorted(m["value"] for m in methods if m["value"] is not None)
    if not values:
        return {"methods": methods, "low": None, "high": None, "mid": None, "verdict": "insufficient_data",
                "price": price, "gap_pct": None, "analyst_target": fundamentals.get("analyst_target_price"),
                "target_gap_pct": None}

    low, high = values[0], values[-1]
    mid = values[len(values) // 2] if len(values) % 2 else (values[len(values) // 2 - 1] + values[len(values) // 2]) / 2

    verdict = "unknown"
    gap = None
    if price:
        # The gap is measured to the *nearest edge* of the range, so "X% above
        # fair value" means above even the most generous estimate - a
        # deliberately conservative way to state it.
        if price < low:
            verdict = "undervalued"
            gap = (price - low) / low * 100
        elif price > high:
            verdict = "overvalued"
            gap = (price - high) / high * 100
        else:
            verdict = "fair"
            gap = (price - mid) / mid * 100

    target = fundamentals.get("analyst_target_price")
    target_gap = (target - mid) / mid * 100 if target and mid else None

    return {
        "methods": methods,
        "low": low,
        "high": high,
        "mid": mid,
        "price": price,
        "verdict": verdict,
        "gap_pct": gap,
        "analyst_target": target,
        "target_gap_pct": target_gap,
    }
