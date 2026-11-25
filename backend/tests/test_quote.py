"""Current quote on paid Alpha Vantage plans: parsing, entitlement fallback,
caching, and that nothing is called on the free plan."""

from app.config import settings
from app.core import limits
from app.services import alpha_vantage_client as av, quote_service
from tests.test_assets import _register_and_login, _stub_alpha_vantage

QUOTE = {"Global Quote": {"01. symbol": "AAPL", "02. open": "230.10", "03. high": "233.00", "04. low": "229.50",
                          "05. price": "232.45", "06. volume": "41234567", "07. latest trading day": "2026-11-24",
                          "08. previous close": "229.90", "09. change": "2.55", "10. change percent": "1.1092%"}}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_parse_global_quote(monkeypatch):
    calls = []
    monkeypatch.setattr(av, "_get", lambda params, key: calls.append(params) or QUOTE)
    q = av.get_quote("AAPL", "k", "delayed")
    assert q["price"] == 232.45 and q["change_pct"] == 1.1092 and q["latest_trading_day"] == "2026-11-24"
    assert calls[0]["entitlement"] == "delayed"
    monkeypatch.setattr(av, "_get", lambda params, key: {"Global Quote - DATA DELAYED BY 15 MINUTES": QUOTE["Global Quote"]})
    assert av.get_quote("AAPL", "k", "delayed")["price"] == 232.45  # suffix on the block name is accepted


def test_free_plan_never_calls_the_quote(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "q1@example.com")
    client.post("/api/assets/AAPL/refresh", headers=_auth(token))
    monkeypatch.setattr(av, "get_quote", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no quote on free plan")))
    assert client.get("/api/assets/AAPL/quote", headers=_auth(token)).json() == {"available": False, "quote": None}
    item = client.post("/api/watchlist/AAPL", headers=_auth(token)).json()
    assert item["quote_price"] is None


def test_premium_quote_falls_back_to_end_of_day_and_is_cached(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "q2@example.com")
    client.post("/api/assets/AAPL/refresh", headers=_auth(token))
    monkeypatch.setattr(settings, "alpha_vantage_premium", True)
    monkeypatch.setattr(settings, "alpha_vantage_entitlement", "delayed")
    calls = []

    def fake(symbol, key, entitlement=None):
        calls.append(entitlement)
        if entitlement:
            raise av.AlphaVantageError("entitlement not activated")
        return {"price": 232.45, "change_pct": 1.1, "latest_trading_day": "2026-11-24"}

    monkeypatch.setattr(av, "get_quote", fake)
    body = client.get("/api/assets/AAPL/quote", headers=_auth(token)).json()
    assert body["available"] and body["quote"]["mode"] == "end_of_day" and body["quote"]["price"] == 232.45
    client.get("/api/assets/AAPL/quote", headers=_auth(token))
    assert calls == ["delayed", None]  # second request served from the 60-second cache
    assert client.get("/api/assets/2222.SR/quote", headers=_auth(token)).json()["available"] is False


def test_premium_raises_the_refresh_limit(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "q3@example.com")
    monkeypatch.setattr(settings, "alpha_vantage_premium", True)
    for _ in range(limits.PREMIUM_REFRESH_LIMIT):
        assert client.post("/api/assets/AAPL/refresh", headers=_auth(token)).status_code == 200
    assert client.post("/api/assets/AAPL/refresh", headers=_auth(token)).status_code == 429
