"""Investor lenses: how the published methods of famous investors would look
at a stock - not what they bought.

Each lens turns a documented rule into checks on Basira's own data:
- Graham: the defensive-investor tests in The Intelligent Investor, ch. 14
  (P/E at most 15, P/B at most 1.5, P/E x P/B at most 22.5, current ratio
  at least 2, positive earnings, a dividend).
- Buffett: Berkshire's published acquisition criteria (consistent earning
  power, good return on equity with little or no debt, a simple business)
  and "a wonderful company at a fair price" (1989 letter).
- Lynch: One Up on Wall Street - the P/E of a fairly priced company equals
  its growth rate (PEG about 1), and every stock belongs to a category.
- Templeton: "the time of maximum pessimism is the best time to buy" - a
  deep fall and bad news while the business still has value.

A check is True (met), False (not met) or None (no data); the lens result
counts only the checks that could be made. Qualitative points (a simple,
understandable business) are left to the reader and the AI explanation.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta


def _num(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _check(key: str, value, ok, shown: str | None = None) -> dict:
    return {"key": key, "value": shown if shown is not None else value, "ok": ok}


def _f(v, digits=1, suffix=""):
    return None if v is None else f"{v:,.{digits}f}{suffix}"


def _result(checks: list[dict]) -> dict:
    made = [c for c in checks if c["ok"] is not None]
    met = sum(1 for c in made if c["ok"])
    if len(made) < max(2, len(checks) // 2):
        fit = "insufficient"
    elif met == len(made):
        fit = "fits"
    elif met >= len(made) / 2:
        fit = "partly"
    else:
        fit = "no"
    return {"checks": checks, "met": met, "checked": len(made), "total": len(checks), "fit": fit}


def compute(price: float | None, fundamentals: dict | None, statement: dict | None, valuation: dict | None,
            weekly: list[dict] | None = None, news_sentiment: list[float] | None = None,
            annual_statement: bool = False) -> dict:
    """All four lenses. `statement`: latest {revenue, net_income, total_debt,
    total_equity, current_assets, current_liabilities}; quarterly unless
    `annual_statement` (Saudi stocks report yearly)."""
    f = fundamentals or {}
    s = statement or {}
    eps, bvps = _num(f.get("eps")), _num(f.get("book_value_per_share"))
    pe = _num(f.get("pe_ratio"))
    if pe is None and price and eps and eps > 0:
        pe = price / eps
    pb = price / bvps if price and bvps and bvps > 0 else None
    ca, cl = _num(s.get("current_assets")), _num(s.get("current_liabilities"))
    current_ratio = ca / cl if ca is not None and cl else None
    ni, equity, debt = _num(s.get("net_income")), _num(s.get("total_equity")), _num(s.get("total_debt"))
    roe = (ni * (1 if annual_statement else 4)) / equity * 100 if ni is not None and equity and equity > 0 else None
    de = debt / equity if debt is not None and equity and equity > 0 else None
    growth = _num(f.get("earnings_growth_yoy"))
    growth_pct = growth * 100 if growth is not None else None
    dividend = _num(f.get("dividend_per_share"))
    v = valuation or {}
    fair_low, fair_high, fair_mid = _num(v.get("low")), _num(v.get("high")), _num(v.get("mid"))

    # ---- Graham
    graham = _result([
        _check("pe_max_15", pe, None if pe is None else (0 < pe <= 15), _f(pe)),
        _check("pb_max_1_5", pb, None if pb is None else pb <= 1.5, _f(pb, 2)),
        _check("pe_x_pb_max_22_5", None, None if pe is None or pb is None else (0 < pe * pb <= 22.5),
               _f(pe * pb if pe is not None and pb is not None else None)),
        _check("current_ratio_min_2", current_ratio, None if current_ratio is None else current_ratio >= 2, _f(current_ratio, 2)),
        _check("positive_earnings", eps, None if eps is None else eps > 0, _f(eps, 2)),
        _check("pays_dividend", dividend, None if dividend is None else dividend > 0, _f(dividend, 2)),
    ])

    # ---- Buffett
    year_ago = f.get("year_ago") or {}
    ya_ni = _num(year_ago.get("net_income"))
    fcf = [_num(x.get("free_cash_flow")) for x in f.get("cash_flow_history") or []]
    fcf = [x for x in fcf if x is not None]
    consistent = None
    if ni is not None and (ya_ni is not None or fcf):
        consistent = ni > 0 and (ya_ni is None or ya_ni > 0) and all(x > 0 for x in fcf)
    shown_fcf = f"{sum(1 for x in fcf if x > 0)}/{len(fcf)}" if fcf else None
    buffett = _result([
        _check("consistent_earning_power", None, consistent, shown_fcf),
        _check("roe_min_15", roe, None if roe is None else roe >= 15, _f(roe, 1, "%")),
        _check("little_debt", de, None if de is None else de <= 0.5, _f(de, 2)),
        _check("fair_price", price, None if price is None or fair_high is None else price <= fair_high,
               None if price is None or fair_high is None else f"{price:,.2f} / {fair_high:,.2f}"),
    ])

    # ---- Lynch
    peg = pe / growth_pct if pe and growth_pct and growth_pct > 0 else None
    if growth_pct is None:
        category = None
    elif ni is not None and ni <= 0:
        category = "turnaround"
    elif growth_pct >= 20:
        category = "fast_grower"
    elif growth_pct >= 5:
        category = "stalwart"
    elif growth_pct >= 0:
        category = "slow_grower"
    else:
        category = "declining"
    lynch = _result([
        _check("peg_max_1", peg, None if peg is None else peg <= 1, _f(peg, 2)),
        _check("earnings_growing", growth_pct, None if growth_pct is None else growth_pct > 0, _f(growth_pct, 1, "%")),
        _check("low_debt", de, None if de is None else de <= 1, _f(de, 2)),
    ])
    lynch["category"] = category

    # ---- Templeton
    drop = None
    if price and weekly:
        cutoff = date.today() - timedelta(days=365)
        year = [_num(p.get("close")) for p in weekly
                if p.get("close") and datetime.strptime(str(p["date"])[:10], "%Y-%m-%d").date() >= cutoff]
        high = max([x for x in year if x] + [price]) if year else None
        drop = (price / high - 1) * 100 if high else None
    mood = sum(news_sentiment) / len(news_sentiment) if news_sentiment else None
    templeton = _result([
        _check("fell_30_from_high", drop, None if drop is None else drop <= -30, _f(drop, 0, "%")),
        _check("bad_news_mood", mood, None if mood is None else mood < -0.05, _f(mood, 2)),
        _check("still_has_value", price, None if price is None or fair_mid is None else price <= fair_mid,
               None if price is None or fair_mid is None else f"{price:,.2f} / {fair_mid:,.2f}"),
    ])

    return {"graham": graham, "buffett": buffett, "lynch": lynch, "templeton": templeton,
            "inputs": {"pe": pe, "pb": pb, "roe": roe, "debt_to_equity": de, "peg": peg, "growth_pct": growth_pct,
                       "drop_from_high": drop, "fair_low": fair_low, "fair_high": fair_high}}


LENS_IDS = {"graham": "LG", "buffett": "LB", "lynch": "LL", "templeton": "LT"}


def context_lines(lenses: dict) -> list[str]:
    """Plain lines for the AI, one per lens, with the check results."""
    out = []
    names = {"graham": "Graham (defensive investor tests)", "buffett": "Buffett (Berkshire criteria, wonderful company at a fair price)",
             "lynch": "Lynch (PEG and stock category)", "templeton": "Templeton (buy at maximum pessimism if value remains)"}
    for key, sid in LENS_IDS.items():
        lens = lenses[key]
        checks = "; ".join(f"{c['key']}={c['value'] if c['value'] is not None else 'n/a'} -> "
                           f"{'met' if c['ok'] else 'not met' if c['ok'] is False else 'no data'}" for c in lens["checks"])
        extra = f"; category={lens.get('category')}" if key == "lynch" else ""
        out.append(f"[{sid}] {names[key]}: {lens['met']}/{lens['checked']} checks met ({lens['fit']}){extra}. {checks}")
    return out
