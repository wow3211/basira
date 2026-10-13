"""Saudi (Tadawul) stocks via Sahmk: ticker handling, ingestion on a full
plan and on the Free plan, ratio skipping, currency, key validation. All
Sahmk calls are stubbed - no network or real key."""

from app.config import settings
from app.services import asset_ingestion, sahmk_client as sahmk
from app.services.ratio_engine import compute_ratios
from tests.test_assets import _register_and_login

QUOTE = {
    "symbol": "2222", "name_en": "Saudi Arabian Oil Co", "price": 26.6, "open": 26.5, "high": 26.68,
    "low": 26.52, "volume": 6601208, "updated_at": "2026-10-07T12:20:00+00:00",
}
COMPANY = {"name_en": "SAUDI ARAMCO", "sector_name": "Energy", "fundamentals": {"shares_outstanding": 242000000000}}
HISTORY = [
    {"date": "2026-10-06", "open_price": 26.4, "high_price": 26.7, "low_price": 26.3, "close_price": 26.5, "volume": 5000000},
    {"date": "2026-10-05", "open_price": 26.0, "high_price": 26.5, "low_price": 25.9, "close_price": 26.4, "volume": 4000000},
]
FINANCIALS = {
    "year": 2025, "quarter": 4, "revenue": 1_700_000_000_000.0, "net_income": 400_000_000_000.0,
    "total_debt": 300_000_000_000.0, "total_equity": 1_500_000_000_000.0,
    "current_assets": None, "current_liabilities": None,
}


def _stub_sahmk(monkeypatch, plan="starter"):
    monkeypatch.setattr(settings, "sahmk_api_key", "test-sahmk-key")
    monkeypatch.setattr(asset_ingestion.sahmk, "get_quote", lambda code, key: QUOTE)

    def company(code, key):
        if plan == "free":
            return {"name_en": "SAUDI ARAMCO", "sector_name": "Energy"}
        return COMPANY

    def history(code, key, days=45):
        if plan == "free":
            raise sahmk.SahmkPlanError("plan")
        return HISTORY

    def financials(code, key):
        if plan == "free":
            raise sahmk.SahmkPlanError("plan")
        return FINANCIALS

    monkeypatch.setattr(asset_ingestion.sahmk, "get_company", company)
    monkeypatch.setattr(asset_ingestion.sahmk, "get_daily_history", history)
    monkeypatch.setattr(asset_ingestion.sahmk, "get_latest_financials", financials)


def test_ticker_parsing():
    assert sahmk.parse_saudi_ticker("2222") == "2222"
    assert sahmk.parse_saudi_ticker("2222.sr") == "2222"
    assert sahmk.parse_saudi_ticker("AAPL") is None
    assert sahmk.canonical_ticker("2222") == "2222.SR"
    assert sahmk.canonical_ticker("aapl") == "AAPL"


def test_saudi_refresh_on_a_full_plan_gives_prices_thesis_and_sar(client, monkeypatch):
    _stub_sahmk(monkeypatch)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'saudi1@example.com')}"}

    body = client.post("/api/assets/2222/refresh", headers=headers).json()
    assert body["ticker"] == "2222.SR"
    assert body["asset_name"] == "Saudi Arabian Oil Co"
    assert body["currency"] == "SAR"
    assert body["exchange"] == "Tadawul"
    assert body["prices"][0]["date"] == "2026-10-07" and body["prices"][0]["close_price"] == 26.6
    assert len(body["prices"]) == 3
    # No current assets/liabilities from Sahmk -> only the two computable ratios.
    assert {r["ratio_name"] for r in body["financial_ratios"]} == {"Debt-to-Equity", "Net Profit Margin"}
    assert body["investment_thesis"] is not None

    # GET works with either spelling of the ticker.
    for spelling in ("2222", "2222.SR", "2222.sr"):
        assert client.get(f"/api/assets/{spelling}", headers=headers).json()["ticker"] == "2222.SR"


def test_saudi_refresh_on_the_free_plan_still_gives_a_price(client, monkeypatch):
    _stub_sahmk(monkeypatch, plan="free")
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'saudi2@example.com')}"}

    body = client.post("/api/assets/2222.SR/refresh", headers=headers).json()
    assert body["prices"][0]["close_price"] == 26.6
    assert len(body["prices"]) == 1
    assert body["financial_statements"] == []
    assert body["investment_thesis"] is None  # no financials on Free -> "insufficient data" flow


def test_saudi_refresh_without_a_key_is_a_clean_502(client, monkeypatch):
    monkeypatch.setattr(settings, "sahmk_api_key", "")
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'saudi3@example.com')}"}
    resp = client.post("/api/assets/2222/refresh", headers=headers)
    assert resp.status_code == 502
    assert "Sahmk" in resp.json()["detail"]


def test_us_tickers_still_use_alpha_vantage_not_sahmk(client, monkeypatch):
    from tests.test_assets import _stub_alpha_vantage

    _stub_alpha_vantage(monkeypatch)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'saudi4@example.com')}"}
    monkeypatch.setattr(
        asset_ingestion.sahmk, "get_quote", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Sahmk used for US"))
    )
    body = client.post("/api/assets/AAPL/refresh", headers=headers).json()
    assert body["ticker"] == "AAPL" and body["currency"] == "USD"


def test_saudi_names_resolve_in_the_search_box(client):
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'saudi5@example.com')}"}
    for text in ("aramco", "ارامكو", "2222"):
        assert client.get("/api/assets/resolve", params={"q": text}, headers=headers).json()[0]["ticker"] == "2222.SR"


def test_ratio_engine_skips_ratios_without_inputs():
    class Statement:
        revenue, net_income, total_debt, total_equity = 100.0, 20.0, 50.0, 100.0
        current_assets = current_liabilities = None

    names = {r.ratio_name for r in compute_ratios(Statement)}
    assert names == {"Debt-to-Equity", "Net Profit Margin"}


def test_sahmk_key_validation_in_admin_panel(client, monkeypatch):
    from app.api.routes import data_sources

    monkeypatch.setattr(data_sources.sahmk_client, "ping", lambda key: key == "good")
    assert data_sources._validate_key("Sahmk", "good") is True
    assert data_sources._validate_key("sahmk", "bad") is False
