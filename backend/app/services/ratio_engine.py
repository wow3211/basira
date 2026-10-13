"""Financial Ratio engine (UC03 step 2 - "scores each financial ratio as
Low, Medium, or High risk"). Pure calculation functions, deliberately kept
free of any DB/session code so they're trivial to unit-test with plain
numbers - `xai_engine.py` is what persists the results as FinancialRatio rows.

Three ratios (the ones explicitly named in the GP1 report's
Students/Market Analysts requirements): Current Ratio, Debt-to-Equity, and
Net Profit Margin. This engine only covers the financial-statement side of
UC03 - the alternative flow it implements ("if data is insufficient...
skip") is exactly what `xai_engine.generate_thesis` returning None
represents when there's no financial statement. News-sentiment-based
evidence is a separate, additive pass - see news_engine.py.
"""

from __future__ import annotations

from dataclasses import dataclass

# Used instead of float('inf') when a denominator is zero - keeps the value
# a normal finite float (simpler to store in Postgres/SQLite and to render
# in the UI) while still reading as "extremely high" wherever it shows up.
_VERY_HIGH = 999.99


@dataclass
class RatioResult:
    ratio_name: str
    value: float
    risk_label: str  # "Low" | "Medium" | "High"
    explanation: str


def _current_ratio(current_assets: float, current_liabilities: float) -> RatioResult:
    if current_liabilities == 0:
        value = _VERY_HIGH if current_assets > 0 else 0.0
    else:
        value = current_assets / current_liabilities

    if value < 1.0:
        risk_label = "High"
        explanation = (
            "الشركة تملك أصول متداولة أقل من التزاماتها القصيرة الأجل - "
            "يعني قد تواجه صعوبة بسداد ديونها القريبة إذا احتاجت السيولة فجأة."
        )
    elif value < 1.5:
        risk_label = "Medium"
        explanation = (
            "السيولة مقبولة بس مو مريحة كثير - الأصول المتداولة تغطي الالتزامات "
            "القصيرة بس بهامش أمان محدود."
        )
    else:
        risk_label = "Low"
        explanation = (
            "الشركة تملك سيولة قوية - أصولها المتداولة تغطي التزاماتها القصيرة "
            "الأجل بشكل مريح."
        )
    return RatioResult("Current Ratio", value, risk_label, explanation)


def _debt_to_equity(total_debt: float, total_equity: float) -> RatioResult:
    if total_equity <= 0:
        # Negative/zero equity is itself a major red flag, independent of the
        # debt figure - treat as the worst case rather than dividing by a
        # non-positive number.
        return RatioResult(
            "Debt-to-Equity",
            _VERY_HIGH if total_debt > 0 else 0.0,
            "High",
            "حقوق الملكية صفر أو سالبة - وضع مالي محفوف بالمخاطر، الشركة تعتمد "
            "على الدين بشكل كبير جداً مقارنة بما تملكه فعلياً.",
        )

    value = total_debt / total_equity
    if value < 1.0:
        risk_label = "Low"
        explanation = (
            "الشركة تعتمد على حقوق الملكية أكثر من الدين لتمويل نفسها - مستوى "
            "استدانة صحي نسبياً."
        )
    elif value < 2.0:
        risk_label = "Medium"
        explanation = (
            "الشركة تستخدم الدين بشكل معتدل - مستوى مقبول بس يستاهل مراقبة إذا زاد."
        )
    else:
        risk_label = "High"
        explanation = (
            "الشركة تعتمد على الدين بشكل كبير مقارنة بحقوق الملكية - هذا يزيد "
            "المخاطر المالية خصوصاً وقت ضعف الأرباح أو ارتفاع الفوائد."
        )
    return RatioResult("Debt-to-Equity", value, risk_label, explanation)


def _net_profit_margin(revenue: float, net_income: float) -> RatioResult:
    if revenue == 0:
        return RatioResult(
            "Net Profit Margin",
            0.0,
            "High",
            "ما فيه إيرادات مسجّلة لهذا الربع - ما نقدر نحسب هامش الربح.",
        )

    value = net_income / revenue
    if value < 0.05:
        risk_label = "High"
        explanation = (
            "هامش الربح ضعيف (أقل من ٥٪ من الإيرادات) - الشركة تحول جزء صغير "
            "جداً من مبيعاتها إلى ربح فعلي."
        )
    elif value < 0.15:
        risk_label = "Medium"
        explanation = "هامش ربح متوسط - أداء مقبول بدون تميّز واضح."
    else:
        risk_label = "Low"
        explanation = (
            "هامش ربح قوي (أكثر من ١٥٪ من الإيرادات) - الشركة تحول جزء كبير "
            "من مبيعاتها إلى ربح فعلي، مؤشر جيد على الكفاءة التشغيلية."
        )
    return RatioResult("Net Profit Margin", value, risk_label, explanation)


def compute_ratios(statement) -> list[RatioResult]:
    """Takes a FinancialStatement (or anything with the same attribute
    names) and returns the ratios this engine can compute from it. A ratio
    whose inputs the provider didn't report (e.g. Saudi statements have no
    current assets/liabilities) is skipped rather than guessed."""
    results: list[RatioResult] = []
    if statement.current_assets is not None and statement.current_liabilities is not None:
        results.append(_current_ratio(statement.current_assets, statement.current_liabilities))
    if statement.total_debt is not None:
        results.append(_debt_to_equity(statement.total_debt, statement.total_equity))
    results.append(_net_profit_margin(statement.revenue, statement.net_income))
    return results


_EXPLANATIONS_EN = {
    ("Current Ratio", "High"): (
        "The company holds fewer current assets than short-term obligations - it may struggle "
        "to pay near-term debts if it suddenly needs cash."
    ),
    ("Current Ratio", "Medium"): (
        "Liquidity is acceptable but not comfortable - current assets cover short-term "
        "obligations, with only a limited safety margin."
    ),
    ("Current Ratio", "Low"): (
        "The company has strong liquidity - its current assets comfortably cover its "
        "short-term obligations."
    ),
    ("Debt-to-Equity", "Low"): (
        "The company relies more on equity than debt to fund itself - a relatively healthy "
        "level of borrowing."
    ),
    ("Debt-to-Equity", "Medium"): (
        "The company uses a moderate amount of debt - acceptable, but worth watching if it grows."
    ),
    ("Debt-to-Equity", "High"): (
        "The company relies heavily on debt compared with its equity - this raises financial "
        "risk, especially when profits weaken or interest rates rise."
    ),
    ("Net Profit Margin", "High"): (
        "Profit margin is weak (below 5% of revenue) - the company turns only a small share "
        "of its sales into actual profit."
    ),
    ("Net Profit Margin", "Medium"): "Average profit margin - acceptable performance without a clear edge.",
    ("Net Profit Margin", "Low"): (
        "Strong profit margin (above 15% of revenue) - the company turns a large share of its "
        "sales into profit, a good sign of operating efficiency."
    ),
}

_NEGATIVE_EQUITY_EN = (
    "Equity is zero or negative - a risky financial position; the company depends on debt far "
    "more than on what it actually owns."
)


def explain_en(ratio_name: str, risk_label: str, value: float | None = None) -> str | None:
    """English version of the plain-language explanation stored (in Arabic)
    on FinancialRatio.explanation, chosen from the same ratio/risk tiers."""
    if ratio_name == "Debt-to-Equity" and risk_label == "High" and value is not None and (value >= _VERY_HIGH or value == 0.0):
        return _NEGATIVE_EQUITY_EN
    return _EXPLANATIONS_EN.get((ratio_name, risk_label))
