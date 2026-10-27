"""Sector tags for world news, and news grouped by the watchlist's industries."""
from datetime import datetime, timedelta

from app.services import ai_analyst, asset_ingestion, news_feed_client, sectors
from tests.test_assets import _register_and_login, _stub_alpha_vantage


def test_keyword_tags_and_asset_mapping():
    assert sectors.keyword_sectors("Oil jumps as refineries shut") == ["energy"]
    assert "technology" in sectors.keyword_sectors("Nvidia chips power AI boom")
    assert sectors.keyword_sectors("أرامكو تعلن نتائج الربع الثالث") == ["energy"]
    assert sectors.keyword_sectors("Celebrity wedding") == ["macro"]
    assert sectors.sector_for_asset("ENERGY & TRANSPORTATION", "AIR TRANSPORTATION") == "industrials"
    assert sectors.sector_for_asset("TECHNOLOGY") == "technology"
    assert sectors.sector_for_asset("البنوك") == "financials"


def _world(lang=None, limit=25):
    now = datetime.utcnow()
    rows = [("Oil jumps as refineries shut", 1), ("Apple unveils new AI chips for cloud", 2), ("Fed holds rates", 3)]
    return [{"headline": h, "source": "Reuters", "url": f"https://w/{i}", "publish_date": now - timedelta(hours=i), "language": "en"} for h, i in rows]


def test_filter_by_sector_and_watchlist_groups(client, monkeypatch):
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    _stub_alpha_vantage(monkeypatch)  # FAKE_OVERVIEW is a TECHNOLOGY company (AAPL)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'sec@example.com')}"}

    body = client.get("/api/market/news?sector=energy&lang=en", headers=headers).json()
    assert [i["headline"] for i in body["items"]] == ["Oil jumps as refineries shut"]
    counts = {s["key"]: s["count"] for s in body["sectors"]}
    assert counts["energy"] == 1 and counts["technology"] == 1 and counts["macro"] >= 1

    assert client.get("/api/market/watchlist-news", headers=headers).json() == []
    client.post("/api/assets/AAPL/refresh", headers=headers)
    client.post("/api/watchlist/AAPL", headers=headers)
    groups = client.get("/api/market/watchlist-news?lang=en", headers=headers).json()
    assert groups[0]["key"] == "technology" and groups[0]["stocks"][0]["ticker"] == "AAPL"
    assert [i["headline"] for i in groups[0]["items"]] == ["Apple unveils new AI chips for cloud"]


def test_ai_tags_win_over_keywords(client, monkeypatch):
    from app.database import get_db
    from app.main import app
    from app.services import market_service

    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    monkeypatch.setattr(asset_ingestion, "resolve_ai_key", lambda db: "sk-ant-x")
    monkeypatch.setattr(market_service, "resolve_ai_key", lambda db: "sk-ant-x")
    monkeypatch.setattr(ai_analyst, "tag_sectors", lambda key, heads, keys: {i: ["utilities"] for i in range(len(heads))})
    db = next(app.dependency_overrides[get_db]())
    market_service.refresh_world_news(db, force=True)
    out = market_service.news_by_sector(db, "utilities", "en")
    assert len(out["items"]) == 3
