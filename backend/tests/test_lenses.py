"""Investor lenses: published rules turned into checks on Basira's data."""
from datetime import date, timedelta

from app.services import ai_analyst, investor_lenses
from tests.test_assets import FAKE_NEWS_MIXED, _register_and_login, _stub_alpha_vantage
from tests.test_market import _admin_with_key

CHEAP = {"eps": 10.0, "book_value_per_share": 80.0, "pe_ratio": 10.0, "dividend_per_share": 3.0,
         "earnings_growth_yoy": 0.12, "year_ago": {"net_income": 90.0},
         "cash_flow_history": [{"free_cash_flow": 50.0}, {"free_cash_flow": 40.0}, {"free_cash_flow": 45.0}]}
STATEMENT = {"revenue": 1000.0, "net_income": 100.0, "total_debt": 200.0, "total_equity": 800.0,
             "current_assets": 500.0, "current_liabilities": 200.0}


def _by_key(lens):
    return {c["key"]: c["ok"] for c in lens["checks"]}


def test_cheap_quality_company_fits_graham_and_buffett():
    out = investor_lenses.compute(100.0, CHEAP, STATEMENT, {"low": 90, "high": 140, "mid": 115})
    g = _by_key(out["graham"])
    assert g == {"pe_max_15": True, "pb_max_1_5": True, "pe_x_pb_max_22_5": True, "current_ratio_min_2": True,
                 "positive_earnings": True, "pays_dividend": True}
    assert out["graham"]["fit"] == "fits"
    b = _by_key(out["buffett"])
    assert b["consistent_earning_power"] and b["roe_min_15"] and b["little_debt"] and b["fair_price"]  # ROE 50% annualised
    assert round(out["inputs"]["peg"], 2) == 0.83 and out["lynch"]["category"] == "stalwart"


def test_expensive_growth_stock_fails_graham_and_missing_data_is_not_a_fail():
    f = {"eps": 2.0, "book_value_per_share": 5.0, "earnings_growth_yoy": 0.30}
    out = investor_lenses.compute(120.0, f, None, None)
    g = _by_key(out["graham"])
    assert g["pe_max_15"] is False and g["pb_max_1_5"] is False and g["current_ratio_min_2"] is None
    assert out["lynch"]["category"] == "fast_grower" and _by_key(out["lynch"])["peg_max_1"] is False  # 60 / 30 = 2
    assert out["buffett"]["fit"] == "insufficient"


def test_templeton_pessimism():
    weekly = [{"date": (date.today() - timedelta(weeks=i)).isoformat(), "close": 100.0 if i > 10 else 60.0} for i in range(40)]
    out = investor_lenses.compute(55.0, CHEAP, STATEMENT, {"low": 50, "high": 90, "mid": 70}, weekly=weekly, news_sentiment=[-0.4, -0.2])
    assert _by_key(out["templeton"]) == {"fell_30_from_high": True, "bad_news_mood": True, "still_has_value": True}
    assert any("[LT]" in line and "3/3" in line for line in investor_lenses.context_lines(out))


def test_lenses_endpoint_open_to_users(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'lens1@example.com')}"}
    assert client.get("/api/advisor/lenses/AAPL", headers=headers).status_code == 404
    client.post("/api/assets/AAPL/refresh", headers=headers)
    body = client.get("/api/advisor/lenses/AAPL", headers=headers).json()
    assert body["ticker"] == "AAPL" and set(body) >= {"graham", "buffett", "lynch", "templeton"}


def test_advisor_explains_through_lenses(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    headers = _admin_with_key(client, monkeypatch, "lens2@example.com")
    client.post("/api/assets/AAPL/refresh", headers=headers)

    def fake_call(api_key, model, system, user, tool, max_tokens):
        if tool["name"] != "advisor_call":
            return {"items": []}
        assert "[LB] Buffett" in user and "Never claim" in system
        return {"stance": "hold", "confidence": "low", "summary": "s",
                "reasons": [{"title": "t", "text": "x", "sources": ["F", "LG"]}], "risks": [], "change_mind": "",
                "lens_views": [{"lens": "buffett", "view": "طريقة بافت تبي عائد عالي على حقوق المساهمين", "sources": ["LB"]},
                               {"lens": "graham", "view": "بلا مصدر العدسة", "sources": ["F"]},
                               {"lens": "buffett", "view": "تكرار", "sources": ["LB"]}]}

    monkeypatch.setattr(ai_analyst, "_call_tool", fake_call)
    call = client.post("/api/advisor/AAPL", headers=headers).json()
    assert [v["lens"] for v in call["lens_views"]] == ["buffett"]
    assert set(call["lenses"]) == {"graham", "buffett", "lynch", "templeton"} and call["sources"]["LB"]["type"] == "lens"
