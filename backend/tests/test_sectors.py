"""Sector tags for world news, and news grouped by the watchlist's industries."""
from datetime import datetime, timedelta

from app.services import ai_analyst, asset_ingestion, news_feed_client, sectors
from tests.test_assets import _register_and_login, _stub_alpha_vantage


def test_keyword_tags_and_asset_mapping():
    assert sectors.keyword_sectors("Oil jumps as refineries shut") == ["energy"]
    assert "technology" in sectors.keyword_sectors("Nvidia chips power AI boom")
    assert sectors.keyword_sectors("أرامكو تعلن نتائج الربع الثالث") == ["energy"]
    assert sectors.keyword_sectors("Celebrity wedding") == ["none"]  # not market news
    assert sectors.keyword_sectors("Leaders meet for trade talks") == ["macro"]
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


def test_off_topic_headlines_are_recognised():
    for text in ["I'm 62 with $1.2 million saved. Can I retire?", "Best credit cards for travel this month",
                 "Premier League: late goal seals the title", "Black Friday deals you can still get",
                 "مباراة الهلال والنصر تنتهي بالتعادل", "مسلسل جديد يتصدر المشاهدات"]:
        assert sectors.off_topic(text), text
    for text in ["Oil jumps as refineries shut", "Fed holds interest rates steady", "Apple unveils new chips",
                 "ارتفاع أسعار النفط بعد قرار أوبك", "البنك المركزي يثبت أسعار الفائدة"]:
        assert not sectors.off_topic(text), text


def test_off_topic_world_news_is_hidden_everywhere(client, monkeypatch):
    from datetime import datetime

    now = datetime.utcnow()

    def feed(lang=None, limit=25):
        return [
            {"headline": "Oil jumps as refineries shut", "source": "S", "url": "https://x.test/oil", "publish_date": now, "language": "en"},
            {"headline": "Premier League: late goal seals the title", "source": "S", "url": "https://x.test/sport", "publish_date": now, "language": "en"},
            {"headline": "I'm 62 with $1.2 million saved. Can I retire?", "source": "S", "url": "https://x.test/advice", "publish_date": now, "language": "en"},
        ]

    monkeypatch.setattr(news_feed_client, "fetch_world_news", feed)
    client.post("/api/auth/register", json={"full_name": "N", "email": "offtopic@example.com", "password": "s3cret123"})
    token = client.post("/api/auth/login", data={"username": "offtopic@example.com", "password": "s3cret123"}).json()["access_token"]
    body = client.get("/api/market/news?lang=en", headers={"Authorization": f"Bearer {token}"}).json()
    urls = [i["url"] for i in body["items"]]
    assert "https://x.test/oil" in urls
    assert "https://x.test/sport" not in urls and "https://x.test/advice" not in urls


def test_ai_empty_tag_hides_a_headline_only_when_keywords_agree(client, monkeypatch):
    from datetime import datetime

    from app.config import settings

    now = datetime.utcnow()
    monkeypatch.setattr(news_feed_client, "fetch_world_news", lambda lang=None, limit=25: [
        {"headline": "A quiet afternoon in the village", "source": "S", "url": "https://x.test/village", "publish_date": now, "language": "en"},
        {"headline": "Oil tanker rates climb", "source": "S", "url": "https://x.test/tanker", "publish_date": now, "language": "en"},
    ])
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(ai_analyst, "tag_sectors", lambda key, heads, keys: {i: [] for i in range(len(heads))})
    client.post("/api/auth/register", json={"full_name": "N", "email": "aitag@example.com", "password": "s3cret123"})
    token = client.post("/api/auth/login", data={"username": "aitag@example.com", "password": "s3cret123"}).json()["access_token"]
    from app.services import market_service
    from app.database import get_db
    from app.main import app
    db = next(app.dependency_overrides[get_db]())
    market_service.refresh_world_news(db, force=True)
    body = client.get("/api/market/news?lang=en", headers={"Authorization": f"Bearer {token}"}).json()
    urls = [i["url"] for i in body["items"]]
    assert "https://x.test/village" not in urls  # AI: no market angle, keywords: nothing specific
    assert "https://x.test/tanker" in urls       # AI said nothing, but the keywords clearly say energy
