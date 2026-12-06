"""Top performers by sector: return calculation, ranking, the background job,
the free-plan message and the admin-only rebuild."""

import time
from datetime import date, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.services import alpha_vantage_client as av, sector_leaders
from tests.conftest import TEST_DATABASE_URL
from tests.test_assets import _register_and_login

LAST = date(2026, 11, 20)


def _weeks(start_price: float, weekly_step: float, weeks: int = 60):
    """Weekly closes, newest first, rising by `weekly_step` each week."""
    pts = []
    for i in range(weeks):
        d = LAST - timedelta(days=7 * i)
        pts.append({"date": d.isoformat(), "close": round(start_price + weekly_step * (weeks - 1 - i), 4)})
    return pts


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_period_returns_use_the_last_close_before_each_cutoff():
    pts = [{"date": "2026-11-20", "close": 120}, {"date": "2026-10-23", "close": 110},  # 28 days
           {"date": "2026-08-21", "close": 100},  # 91 days
           {"date": "2025-12-26", "close": 80},  # last close of last year
           {"date": "2025-11-14", "close": 60}]  # >= 365 days
    r = sector_leaders.period_returns(pts)
    assert r["1m"] == round((120 / 110 - 1) * 100, 2)
    assert r["3m"] == 20.0
    assert r["ytd"] == 50.0
    assert r["1y"] == 100.0
    assert sector_leaders.period_returns(pts[:1]) == {}


def test_period_without_enough_history_is_none():
    r = sector_leaders.period_returns([{"date": "2026-11-20", "close": 10}, {"date": "2026-11-13", "close": 9}])
    assert r["1y"] is None and r["1m"] is None


def test_rank_orders_by_return_and_keeps_ten():
    stocks = {}
    for i, (t, _) in enumerate(sector_leaders.UNIVERSE["energy"]):
        stocks[t] = {"price": 10.0, "price_date": "2026-11-20", "returns": {"1y": float(i), "1m": float(-i)}}
    energy = next(s for s in sector_leaders.rank({"stocks": stocks}, "1y", "en") if s["key"] == "energy")
    assert len(energy["items"]) == 10 and energy["items"][0]["rank"] == 1
    assert energy["items"][0]["ticker"] == sector_leaders.UNIVERSE["energy"][-1][0]  # highest 1y first
    changes = [r["change_pct"] for r in energy["items"]]
    assert changes == sorted(changes, reverse=True)
    assert energy["label"] == "Energy & oil" and energy["covered"] == len(stocks)
    tech = next(s for s in sector_leaders.rank({"stocks": stocks}, "1y", "en") if s["key"] == "technology")
    assert tech["items"] == [] and tech["average_pct"] is None
    one_m = next(s for s in sector_leaders.rank({"stocks": stocks}, "1m", "en") if s["key"] == "energy")
    assert one_m["items"][0]["ticker"] == sector_leaders.UNIVERSE["energy"][0][0]


def test_universe_has_no_duplicates_and_enough_per_sector():
    all_tickers = [t for m in sector_leaders.UNIVERSE.values() for t, _ in m]
    assert len(all_tickers) == len(set(all_tickers))
    assert all(len(m) >= 20 for m in sector_leaders.UNIVERSE.values())


def test_free_plan_shows_needs_premium(client, monkeypatch):
    token = _register_and_login(client, "lead1@example.com")
    monkeypatch.setattr(sector_leaders, "start_build", lambda: (_ for _ in ()).throw(AssertionError("no job on free")))
    body = client.get("/api/market/leaders?period=1y", headers=_auth(token)).json()
    assert body["status"] == "needs_premium" and body["sectors"] == []
    assert body["universe"] == sector_leaders.universe_size()


def test_premium_builds_in_background_then_ranks(client, monkeypatch):
    monkeypatch.setattr(settings, "alpha_vantage_premium", True)
    monkeypatch.setattr(settings, "alpha_vantage_api_key", "k")
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    monkeypatch.setattr(sector_leaders, "_session_factory", sessionmaker(bind=engine))
    monkeypatch.setattr(sector_leaders, "UNIVERSE", {"energy": [("XOM", "Exxon Mobil"), ("CVX", "Chevron"),
                                                                 ("BAD", "Broken Co")]})

    def fake_weekly(symbol, key):
        if symbol == "BAD":
            raise av.AlphaVantageError("no data")
        return _weeks(100, 1.0 if symbol == "XOM" else 0.5)

    monkeypatch.setattr(av, "get_weekly_history", fake_weekly)
    token = _register_and_login(client, "lead2@example.com")
    first = client.get("/api/market/leaders?period=3m&lang=en", headers=_auth(token)).json()
    assert first["status"] in ("building", "ready")
    for _ in range(50):
        body = client.get("/api/market/leaders?period=3m&lang=en", headers=_auth(token)).json()
        if body["status"] == "ready" and not body["refreshing"]:
            break
        time.sleep(0.05)
    assert body["status"] == "ready" and body["covered"] == 2
    energy = body["sectors"][0]
    assert [r["ticker"] for r in energy["items"]] == ["XOM", "CVX"]
    assert energy["items"][0]["price_date"] == LAST.isoformat()
    assert body["source"] == "Alpha Vantage" and body["period"] == "3m"
    assert energy["average_pct"] == round(sum(r["change_pct"] for r in energy["items"]) / 2, 2)


def test_only_admin_can_force_rebuild(client):
    token = _register_and_login(client, "lead3@example.com")
    assert client.get("/api/market/leaders?force=true", headers=_auth(token)).status_code == 403


def test_needs_login(client):
    assert client.get("/api/market/leaders").status_code == 401
