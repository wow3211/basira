"""Unit tests for UC03's ratio calculations (app/services/ratio_engine.py).
Plain-number tests, no DB/HTTP involved - these are the actual scoring rules
the XAI thesis card depends on, so each risk tier and the zero-denominator
edge cases are worth pinning down explicitly."""

from types import SimpleNamespace

from app.services.ratio_engine import compute_ratios


def _statement(**overrides):
    base = dict(
        revenue=100.0,
        net_income=20.0,
        total_debt=50.0,
        total_equity=80.0,
        current_assets=40.0,
        current_liabilities=25.0,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _by_name(results, name):
    return next(r for r in results if r.ratio_name == name)


def test_healthy_statement_scores_all_low_risk():
    results = compute_ratios(_statement())
    for r in results:
        assert r.risk_label == "Low"


def test_current_ratio_risk_tiers():
    assert _by_name(compute_ratios(_statement(current_assets=10, current_liabilities=25)), "Current Ratio").risk_label == "High"
    assert _by_name(compute_ratios(_statement(current_assets=30, current_liabilities=25)), "Current Ratio").risk_label == "Medium"
    assert _by_name(compute_ratios(_statement(current_assets=50, current_liabilities=25)), "Current Ratio").risk_label == "Low"


def test_current_ratio_handles_zero_liabilities_without_crashing():
    result = _by_name(compute_ratios(_statement(current_assets=10, current_liabilities=0)), "Current Ratio")
    assert result.risk_label == "Low"
    assert result.value > 0


def test_debt_to_equity_risk_tiers():
    assert _by_name(compute_ratios(_statement(total_debt=40, total_equity=80)), "Debt-to-Equity").risk_label == "Low"
    assert _by_name(compute_ratios(_statement(total_debt=120, total_equity=80)), "Debt-to-Equity").risk_label == "Medium"
    assert _by_name(compute_ratios(_statement(total_debt=200, total_equity=80)), "Debt-to-Equity").risk_label == "High"


def test_debt_to_equity_handles_negative_equity_as_high_risk():
    result = _by_name(compute_ratios(_statement(total_debt=50, total_equity=-10)), "Debt-to-Equity")
    assert result.risk_label == "High"


def test_net_profit_margin_risk_tiers():
    assert _by_name(compute_ratios(_statement(revenue=100, net_income=2)), "Net Profit Margin").risk_label == "High"
    assert _by_name(compute_ratios(_statement(revenue=100, net_income=10)), "Net Profit Margin").risk_label == "Medium"
    assert _by_name(compute_ratios(_statement(revenue=100, net_income=20)), "Net Profit Margin").risk_label == "Low"


def test_net_profit_margin_handles_zero_revenue_without_crashing():
    result = _by_name(compute_ratios(_statement(revenue=0, net_income=0)), "Net Profit Margin")
    assert result.risk_label == "High"
    assert result.value == 0.0
