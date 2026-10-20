"""Fair value engine - pure functions, numbers checkable by hand."""
import math

from app.services import valuation_engine as ve


def test_graham_number_matches_formula():
    m = ve.graham_number(eps=6.0, bvps=4.0)
    assert math.isclose(m["value"], math.sqrt(22.5 * 6 * 4))


def test_graham_skipped_for_losses():
    assert ve.graham_number(-1.0, 4.0)["value"] is None
    assert ve.graham_number(-1.0, 4.0)["skipped"] == "negative_earnings_or_equity"


def test_epv_is_eps_over_discount_rate():
    assert math.isclose(ve.earnings_power_value(5.0)["value"], 50.0)


def test_historical_growth_is_clamped():
    # newest first: 200 <- 100 over 3 years is ~26%/yr, capped at 12%
    assert ve.historical_growth([200, 150, 120, 100]) == ve.MAX_GROWTH
    assert ve.historical_growth([100]) == ve.DEFAULT_GROWTH


def test_dcf_positive_and_skips_banks():
    m = ve.discounted_cash_flow([100e6, 95e6, 90e6], cash=50e6, debt=20e6, shares=10e6)
    assert m["value"] and m["value"] > 0
    assert m["inputs"]["discount_rate"] == ve.DISCOUNT_RATE
    bank = ve.discounted_cash_flow([100e6], 0, 0, 10e6, sector="Financial Services")
    assert bank["value"] is None and bank["skipped"] == "financial_company"


def test_assess_verdicts_and_target_gap():
    fundamentals = {"eps": 6.0, "book_value_per_share": 4.0, "analyst_target_price": 60.0}
    # methods: graham ~23.2, epv 60 -> range 23.2..60
    cheap = ve.assess(20.0, fundamentals)
    assert cheap["verdict"] == "undervalued"
    fair = ve.assess(40.0, fundamentals)
    assert fair["verdict"] == "fair"
    dear = ve.assess(90.0, fundamentals)
    assert dear["verdict"] == "overvalued"
    assert dear["target_gap_pct"] is not None


def test_assess_without_any_method():
    out = ve.assess(10.0, {"eps": None})
    assert out["verdict"] == "insufficient_data" and out["mid"] is None
