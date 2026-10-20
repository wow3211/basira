"""World news + "what is happening in the world" brief."""
from datetime import datetime, timedelta

from sqlalchemy import create_engine, text

from app.services import ai_analyst, news_feed_client
from tests.test_assets import _register_and_login


def _world(lang, limit=25):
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
