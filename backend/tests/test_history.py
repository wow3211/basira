"""Long-range chart data: 3M from daily bars, 1Y/5Y/Max from weekly history."""
from datetime import date, timedelta

from app.services import asset_ingestion
from tests.test_assets import _register_and_login, _stub_alpha_vantage


def _weekly(n_weeks: int):
    start = date.today() - timedelta(days=7)
    return [{"date": (start - timedelta(weeks=i)).isoformat(), "close": 100.0 + i} for i in range(n_weeks)]


def test_ranges_use_daily_then_weekly(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    monkeypatch.setattr(asset_ingestion.av, "get_weekly_history", lambda t, k: _weekly(400))
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'hist@example.com')}"}
    client.post("/api/assets/AAPL/refresh", headers=headers)

    short = client.get("/api/assets/AAPL/history?range=3m", headers=headers).json()
    assert short["interval"] == "daily"

    five = client.get("/api/assets/AAPL/history?range=5y", headers=headers).json()
    assert five["interval"] == "weekly"
    assert 255 <= len(five["points"]) <= 263  # ~5 years of weeks (+ today's daily close if newer)
    dates = [p["date"] for p in five["points"]]
    assert dates == sorted(dates)
    assert len(client.get("/api/assets/AAPL/history?range=max", headers=headers).json()["points"]) >= 400
    assert "5y" in five["available_ranges"]


def test_without_weekly_history_falls_back_to_daily(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'hist2@example.com')}"}
    client.post("/api/assets/AAPL/refresh", headers=headers)
    body = client.get("/api/assets/AAPL/history?range=5y", headers=headers).json()
    assert body["interval"] == "daily" and body["available_ranges"] == ["3m", "6m"]
