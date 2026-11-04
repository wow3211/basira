"""Experimental advisor: admin-only, needs data and a key, stores the price, scores calls later."""
from datetime import date

from app.models.advisor_call import AdvisorCall
from app.services import advisor, ai_analyst
from tests.test_assets import FAKE_NEWS_MIXED, _register_and_login, _stub_alpha_vantage
from tests.test_market import _admin_with_key


def _call(stance, entry=100.0, bench=400.0, months=3, day=date(2026, 1, 2)):
    return AdvisorCall(stance=stance, entry_price=entry, benchmark_entry=bench, horizon_months=months, entry_date=day, detail={})


def test_score_uses_market_and_horizon():
    later = date(2026, 6, 1)
    s = advisor.score(_call("buy"), 110, later, 420, today=later)  # +10% vs market +5%
    assert round(s["return_pct"]) == 10 and round(s["excess_pct"]) == 5 and s["correct"] is True
    assert advisor.score(_call("avoid"), 110, later, 420, today=later)["correct"] is False
    assert advisor.score(_call("hold"), 104, later, 400, today=later)["correct"] is True  # within the 5% band
    early = advisor.score(_call("buy", months=12), 90, later, 400, today=later)
    assert early["finished"] is False and early["correct"] is None and round(early["return_pct"]) == -10


def test_score_without_benchmark_uses_plain_return():
    later = date(2026, 6, 1)
    s = advisor.score(_call("buy", bench=None), 95, later, None, today=later)
    assert s["excess_pct"] is None and s["correct"] is False


def test_only_admins(client):
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'adv1@example.com')}"}
    assert client.get("/api/advisor/calls", headers=headers).status_code == 403
    assert client.post("/api/advisor/AAPL", headers=headers).status_code == 403


def test_call_needs_stock_in_database(client, monkeypatch):
    headers = _admin_with_key(client, monkeypatch, "adv2@example.com")
    r = client.post("/api/advisor/AAPL?horizon=6", headers=headers)
    assert r.status_code == 400 and "analysis page" in r.json()["detail"]
    assert client.post("/api/advisor/AAPL?horizon=5", headers=headers).status_code == 400


def test_call_is_stored_with_price_and_listed(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    headers = _admin_with_key(client, monkeypatch, "adv3@example.com")
    client.post("/api/assets/AAPL/refresh", headers=headers)

    def fake_call(api_key, model, system, user, tool, max_tokens):
        if tool["name"] != "advisor_call":
            return {"items": []}
        assert "Horizon: 6 months" in user
        return {"stance": "buy", "confidence": "medium", "summary": "قيمة جيدة",
                "reasons": [{"title": "ربحية", "text": "هامش ربح قوي", "sources": ["F"]}, {"title": "x", "text": "بلا مصدر", "sources": []}],
                "risks": [{"title": "تنظيم", "text": "تحقيق", "sources": ["N1"]}], "change_mind": "لو نزلت الأرباح"}

    monkeypatch.setattr(ai_analyst, "_call_tool", fake_call)
    call = client.post("/api/advisor/AAPL?horizon=6&lang=ar", headers=headers).json()
    assert call["stance"] == "buy" and call["entry_price"] > 0 and len(call["reasons"]) == 1
    assert call["return_pct"] == 0 and call["finished"] is False
    body = client.get("/api/advisor/calls", headers=headers).json()
    assert body["summary"]["total"] == 1 and body["summary"]["finished"] == 0
    assert client.delete(f"/api/advisor/calls/{call['id']}", headers=headers).status_code == 204
    assert client.get("/api/advisor/calls", headers=headers).json()["summary"]["total"] == 0


def test_call_without_cited_reasons_is_not_saved(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    headers = _admin_with_key(client, monkeypatch, "adv4@example.com")
    client.post("/api/assets/AAPL/refresh", headers=headers)
    monkeypatch.setattr(ai_analyst, "_call_tool", lambda *a, **k: {"stance": "buy", "confidence": "high", "summary": "trust me",
                                                                     "reasons": [{"title": "x", "text": "y", "sources": ["Z"]}], "risks": [], "change_mind": ""})
    assert client.post("/api/advisor/AAPL", headers=headers).status_code == 400
    assert client.get("/api/advisor/calls", headers=headers).json()["summary"]["total"] == 0
