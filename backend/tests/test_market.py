"""World news + "what is happening in the world" brief."""
from datetime import datetime, timedelta

from sqlalchemy import create_engine, text

from app.services import ai_analyst, news_feed_client
from app.services.news_feed_client import fetch_world_news as REAL_FETCH_WORLD_NEWS  # before the autouse stub
from tests.test_assets import _register_and_login


def _world(lang=None, limit=25):
    return [x for lg in ("en", "ar") for x in _world_lang(lg)]


def _world_lang(lang):
    now = datetime.utcnow()
    return [
        {"headline": f"Fed holds rates ({lang})", "source": "Reuters", "url": f"https://w/{lang}/1", "publish_date": now - timedelta(hours=1), "language": lang},
        {"headline": f"Diesel at 20-year high ({lang})", "source": "Bloomberg", "url": f"https://w/{lang}/2", "publish_date": now - timedelta(hours=3), "language": lang},
        {"headline": "Old story", "source": "X", "url": f"https://w/{lang}/3", "publish_date": now - timedelta(days=10), "language": lang},
    ]


def _admin_with_key(client, monkeypatch, email):
    monkeypatch.setattr(ai_analyst, "ping", lambda key: True)
    token = _register_and_login(client, email)
    with create_engine("sqlite:///./test_basira.db").begin() as conn:
        conn.execute(text("UPDATE users SET role = 'admin' WHERE email = :e"), {"e": email})
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/admin/data-sources", json={"provider_name": "Anthropic", "api_key": "sk-ant-x", "endpoint_url": "x"}, headers=headers)
    return headers


def test_without_key_returns_headlines_only(client, monkeypatch):
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'm1@example.com')}"}
    body = client.get("/api/market/brief", headers=headers).json()
    assert body["available"] is False and body["brief"] is None
    assert len(body["headlines"]) == 4  # 2 recent per language; the 10-day-old story is dropped


def test_market_brief_generated_then_cached(client, monkeypatch):
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    headers = _admin_with_key(client, monkeypatch, "m2@example.com")
    calls = []

    def fake_call(api_key, model, system, user, tool, max_tokens):
        if tool["name"] == "tag_sectors":  # world-news sector tagging, tested separately
            return {"items": []}
        calls.append(user)
        assert tool["name"] == "market_brief" and "[W1]" in user
        return {
            "hook": "الديزل يشعل التكاليف!",
            "events": [{"title": "الفائدة", "text": "الفيدرالي ثبّت الفائدة", "sources": ["W1"]}, {"title": "x", "text": "بلا مصدر", "sources": []}],
            "impact": [{"title": "الشحن", "text": "تكاليف الشحن ترتفع", "sources": ["W2"]}],
            "watch": [],
            "takeaway": "الخلاصة",
        }

    monkeypatch.setattr(ai_analyst, "_call_tool", fake_call)
    first = client.get("/api/market/brief?lang=ar", headers=headers).json()
    assert first["available"] and first["cached"] is False
    assert [e["text"] for e in first["brief"]["events"]] == ["الفيدرالي ثبّت الفائدة"]
    assert first["brief"]["sources"]["W1"]["url"].startswith("https://w/")
    second = client.get("/api/market/brief?lang=ar", headers=headers).json()
    assert second["cached"] is True and len(calls) == 1


def test_feeds_merge_and_one_failing_feed_is_skipped(monkeypatch):
    import httpx

    from app.services import news_feed_client as nfc

    rss = """<rss><channel><item><title>Oil rises</title><link>https://c/1</link>
<pubDate>Mon, 19 Oct 2026 08:00:00 GMT</pubDate></item></channel></rss>"""

    class Resp:
        def __init__(self, text, code=200):
            self.text, self.status_code = text, code

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("blocked", request=None, response=None)

    def fake_get(url, timeout, headers, follow_redirects):
        assert follow_redirects is True
        return Resp(rss) if "cnbc" in url else Resp("", 503)

    monkeypatch.setattr(nfc.httpx, "get", fake_get)
    items = REAL_FETCH_WORLD_NEWS("en")
    assert {i["source"] for i in items} == {"CNBC"} and len(items) == 2  # two CNBC feeds


def test_empty_fetch_retries_soon_instead_of_waiting_hours(client, monkeypatch):
    from app.database import get_db
    from app.main import app
    from app.services import market_service

    db = next(app.dependency_overrides[get_db]())
    calls = []

    def failing(lang=None, limit=25):
        calls.append(1)
        raise news_feed_client.NewsFeedError("down")

    monkeypatch.setattr(news_feed_client, "fetch_world_news", failing)
    assert market_service.refresh_world_news(db) == 0
    market_service.refresh_world_news(db)  # inside the 10-minute cool-down: no new attempt
    assert len(calls) == 1
    stamp = market_service._cache(db, "world_news_fetched_at")
    stamp.updated_at = stamp.updated_at - timedelta(minutes=11)
    db.commit()
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    assert market_service.refresh_world_news(db) > 0
