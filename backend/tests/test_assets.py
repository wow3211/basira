"""Tests for UC01/02/04 - search, view, and ingest an asset. All Alpha
Vantage calls are monkeypatched so the suite never touches the network or a
real API key, same approach as test_data_sources.py."""

from datetime import datetime, timedelta

from app.config import settings
from app.services import asset_ingestion

FAKE_OVERVIEW = {
    "ticker": "AAPL",
    "asset_name": "Apple Inc",
    "sector": "Technology",
    "exchange": "NASDAQ",
    "industry": "Consumer Electronics",
    "shares_outstanding": 15000000000,
}

FAKE_PRICES = [
    {"date": "2026-01-02", "open_price": 190.0, "high_price": 195.0, "low_price": 189.0, "close_price": 194.0, "volume": 1000000},
    {"date": "2026-01-01", "open_price": 188.0, "high_price": 191.0, "low_price": 187.0, "close_price": 190.0, "volume": 900000},
]

FAKE_FINANCIALS = {
    "year": 2025,
    "quarter": 4,
    "revenue": 100_000_000.0,
    "net_income": 20_000_000.0,
    "total_debt": 50_000_000.0,
    "total_equity": 80_000_000.0,
    "current_assets": 40_000_000.0,
    "current_liabilities": 25_000_000.0,
}

# Empty by default - most tests don't care about news at all, so
# _stub_alpha_vantage() only needs to opt in when a test is specifically
# about the news-sentiment feature.
FAKE_NEWS: list[dict] = []


def _register_and_login(client, email, password="s3cret123"):
    client.post("/api/auth/register", json={"full_name": "Investor", "email": email, "password": password})
    login = client.post("/api/auth/login", data={"username": email, "password": password})
    return login.json()["access_token"]


def _stub_alpha_vantage(monkeypatch, financials=FAKE_FINANCIALS, news=None):
    # A real key isn't needed since the av.* calls below are stubbed, but
    # ingest_asset() still requires *some* configured key before it'll try -
    # that's the ALPHA_VANTAGE_API_KEY .env fallback path being exercised.
    monkeypatch.setattr(settings, "alpha_vantage_api_key", "test-key")
    monkeypatch.setattr(asset_ingestion.av, "get_company_overview", lambda ticker, key: FAKE_OVERVIEW)
    monkeypatch.setattr(asset_ingestion.av, "get_daily_prices", lambda ticker, key, limit=30: FAKE_PRICES)
    monkeypatch.setattr(asset_ingestion.av, "get_latest_quarterly_financials", lambda ticker, key: financials)
    monkeypatch.setattr(
        asset_ingestion.av, "get_news_sentiment", lambda ticker, key, limit=10: FAKE_NEWS if news is None else news
    )


def test_get_unknown_ticker_returns_404(client):
    token = _register_and_login(client, "investor1@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/assets/AAPL", headers=headers)
    assert resp.status_code == 404


def test_refresh_ingests_and_get_then_returns_it(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "investor2@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    refreshed = client.post("/api/assets/aapl/refresh", headers=headers)
    assert refreshed.status_code == 200
    body = refreshed.json()
    assert body["ticker"] == "AAPL"
    assert body["asset_name"] == "Apple Inc"
    assert len(body["prices"]) == 2
    assert body["prices"][0]["date"] == "2026-01-02"  # newest first
    assert len(body["financial_statements"]) == 1
    assert body["financial_statements"][0]["year"] == 2025

    fetched = client.get("/api/assets/AAPL", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["ticker"] == "AAPL"


def test_refresh_twice_upserts_instead_of_duplicating(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "investor3@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    client.post("/api/assets/AAPL/refresh", headers=headers)
    second = client.post("/api/assets/AAPL/refresh", headers=headers)
    assert second.status_code == 200
    assert len(second.json()["prices"]) == 2  # not 4 - same dates got updated, not duplicated


def test_search_finds_ingested_asset_by_ticker_or_name(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "investor4@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/assets/AAPL/refresh", headers=headers)

    by_ticker = client.get("/api/assets/search?q=AAP", headers=headers)
    assert by_ticker.status_code == 200
    assert len(by_ticker.json()) == 1

    by_name = client.get("/api/assets/search?q=apple", headers=headers)
    assert len(by_name.json()) == 1

    no_match = client.get("/api/assets/search?q=zzz", headers=headers)
    assert no_match.json() == []


def test_refresh_without_api_key_configured_fails_cleanly(client, monkeypatch):
    """No stubbed data source and no ALPHA_VANTAGE_API_KEY in test settings -
    should surface as a clean 502 with a helpful message, not a crash."""
    from app.api.routes import assets as assets_routes

    monkeypatch.setattr(assets_routes.settings, "alpha_vantage_api_key", "")
    token = _register_and_login(client, "investor5@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    assert resp.status_code == 502
    assert "API key" in resp.json()["detail"]


def test_refresh_requires_authentication(client):
    resp = client.post("/api/assets/AAPL/refresh")
    assert resp.status_code == 401


def test_refresh_generates_xai_thesis_from_healthy_financials(client, monkeypatch):
    """UC03 - FAKE_FINANCIALS (20% margin, 0.625 D/E, 1.6 current ratio) score
    Low risk on all three ratios, so the thesis card should come back all
    strengths and no risks."""
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, "investor6@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    body = resp.json()

    assert len(body["financial_ratios"]) == 3
    assert {r["ratio_name"] for r in body["financial_ratios"]} == {
        "Current Ratio",
        "Debt-to-Equity",
        "Net Profit Margin",
    }

    thesis = body["investment_thesis"]
    assert thesis is not None
    assert thesis["overall_assessment"] == "Low"
    assert len(thesis["strengths"]) == 3
    assert thesis["risks"] == []


def test_refresh_generates_xai_thesis_flagging_high_risk_ratios(client, monkeypatch):
    """A leveraged, unprofitable quarter should surface as risks, and the
    overall assessment should be the worst individual ratio (High), not an
    average of the three."""
    risky_financials = {
        "year": 2025,
        "quarter": 4,
        "revenue": 100_000_000.0,
        "net_income": 1_000_000.0,  # 1% margin -> High
        "total_debt": 300_000_000.0,
        "total_equity": 50_000_000.0,  # D/E = 6.0 -> High
        "current_assets": 20_000_000.0,
        "current_liabilities": 40_000_000.0,  # 0.5 -> High
    }
    _stub_alpha_vantage(monkeypatch, financials=risky_financials)
    token = _register_and_login(client, "investor7@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    thesis = resp.json()["investment_thesis"]

    assert thesis["overall_assessment"] == "High"
    assert thesis["strengths"] == []
    assert len(thesis["risks"]) == 3


def test_get_without_financial_statement_has_no_thesis_card(client, monkeypatch):
    """Alt flow: no financial statement yet -> investment_thesis is None
    rather than an error, per the report's 'skip the card' behaviour."""
    _stub_alpha_vantage(monkeypatch, financials=None)
    token = _register_and_login(client, "investor8@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    body = resp.json()
    assert body["financial_statements"] == []
    assert body["financial_ratios"] == []
    assert body["investment_thesis"] is None


# --- UC03 (news-sentiment half) -------------------------------------------

# Relative dates: articles older than 90 days are filtered out as stale.
_RECENT = datetime.utcnow().replace(microsecond=0)

FAKE_NEWS_MIXED = [
    {
        "headline": "AAPL beats earnings expectations, raises guidance",
        "source": "Reuters",
        "url": "https://example.com/aapl-beats",
        "publish_date": _RECENT - timedelta(days=1),
        "sentiment_score": 0.42,  # bullish -> strength
    },
    {
        "headline": "Regulators open new antitrust probe into AAPL",
        "source": "Bloomberg",
        "url": "https://example.com/aapl-probe",
        "publish_date": _RECENT - timedelta(days=2),
        "sentiment_score": -0.50,  # bearish -> risk
    },
    {
        "headline": "AAPL holds annual shareholder meeting",
        "source": "AP",
        "url": "https://example.com/aapl-meeting",
        "publish_date": _RECENT - timedelta(days=3),
        "sentiment_score": 0.02,  # neutral -> no evidence bullet
    },
    {
        "headline": "AAPL mentioned in industry roundup",
        "source": "Wire",
        "url": "https://example.com/aapl-roundup",
        "publish_date": _RECENT - timedelta(days=4),
        "sentiment_score": None,  # unscored -> no evidence bullet
    },
]


def test_refresh_ingests_news_articles_with_sentiment_scores(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    token = _register_and_login(client, "investor9@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    body = resp.json()

    assert len(body["news_articles"]) == 4
    # newest first
    assert body["news_articles"][0]["headline"] == "AAPL beats earnings expectations, raises guidance"
    assert body["news_articles"][0]["sentiment_score"] == 0.42
    assert body["news_articles"][-1]["sentiment_score"] is None


def test_bullish_and_bearish_news_become_thesis_evidence(client, monkeypatch):
    """Healthy financials (all Low risk) plus one bullish + one bearish
    article should add exactly one news strength and one news risk on top
    of the three ratio-based strengths - neutral/unscored articles shouldn't
    contribute a bullet either way."""
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    token = _register_and_login(client, "investor10@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    thesis = resp.json()["investment_thesis"]

    # Healthy financials alone would give 3 strengths / 0 risks (see
    # test_refresh_generates_xai_thesis_from_healthy_financials) - news adds
    # exactly one of each.
    assert len(thesis["strengths"]) == 4
    assert len(thesis["risks"]) == 1
    assert any("beats earnings" in s for s in thesis["strengths"])
    assert any("antitrust probe" in r for r in thesis["risks"])
    # Overall assessment stays driven by the ratios only, not the news.
    assert thesis["overall_assessment"] == "Low"


def test_refresh_survives_news_sentiment_provider_failure(client, monkeypatch):
    """News is a nice-to-have on top of price/financials - if Alpha Vantage
    rejects just the NEWS_SENTIMENT call (e.g. quota exhausted), the refresh
    should still succeed with an empty news list rather than a 502."""
    from app.services import alpha_vantage_client as av

    _stub_alpha_vantage(monkeypatch)

    def _boom(ticker, key, limit=10):
        raise av.AlphaVantageError("Alpha Vantage rate limit reached - try again in a minute.")

    monkeypatch.setattr(asset_ingestion.av, "get_news_sentiment", _boom)

    token = _register_and_login(client, "investor11@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/assets/AAPL/refresh", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["news_articles"] == []
