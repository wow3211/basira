"""Name -> ticker resolution (so "apple" finds AAPL) and the English
version of the plain-language explanations."""

from app.services import alpha_vantage_client as av
from app.services.symbol_lookup import lookup
from tests.test_assets import _register_and_login, _stub_alpha_vantage


def test_company_names_resolve_to_tickers():
    assert lookup("apple")[0]["ticker"] == "AAPL"
    assert lookup("Tesla")[0]["ticker"] == "TSLA"
    assert lookup("microsoft")[0]["ticker"] == "MSFT"


def test_arabic_names_resolve_to_tickers():
    assert lookup("ابل")[0]["ticker"] == "AAPL"
    assert lookup("أمازون")[0]["ticker"] == "AMZN"
    assert lookup("تسلا")[0]["ticker"] == "TSLA"


def test_exact_ticker_beats_name_matches():
    assert lookup("ma")[0]["ticker"] == "MA"
    assert lookup("aapl")[0]["ticker"] == "AAPL"


def test_unknown_text_has_no_local_match():
    assert lookup("zzzzqqq") == []


def test_resolve_endpoint_local_and_remote_fallback(client, monkeypatch):
    token = _register_and_login(client, "resolver@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/assets/resolve", params={"q": "apple"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()[0]["ticker"] == "AAPL"

    # Not in the curated list and remote lookup not requested -> nothing, no API call.
    def boom(*args, **kwargs):
        raise AssertionError("must not call Alpha Vantage without remote=true")

    monkeypatch.setattr(av, "search_symbols", boom)
    assert client.get("/api/assets/resolve", params={"q": "zzzzqqq"}, headers=headers).json() == []

    monkeypatch.setattr(av, "search_symbols", lambda q, key, limit=6: [{"ticker": "ZZZ", "name": "Zzz Corp"}])
    monkeypatch.setattr("app.api.routes.assets._resolve_api_key", lambda db, key: "k")
    resp = client.get("/api/assets/resolve", params={"q": "zzzzqqq", "remote": "true"}, headers=headers)
    assert resp.json() == [{"ticker": "ZZZ", "name": "Zzz Corp"}]


def test_english_language_returns_english_explanations(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "english@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/assets/AAPL/refresh", headers=headers)

    ar = client.get("/api/assets/AAPL", headers=headers).json()
    en = client.get("/api/assets/AAPL", params={"lang": "en"}, headers=headers).json()

    assert any(ord(c) > 0x600 for c in ar["financial_ratios"][0]["explanation"])
    assert all(ord(c) < 0x600 for r in en["financial_ratios"] for c in r["explanation"])
    assert en["investment_thesis"]["strengths"]
    assert all(ord(c) < 0x600 for s in en["investment_thesis"]["strengths"] for c in s)
