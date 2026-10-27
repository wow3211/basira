"""AI brief: citations are enforced, the brief is cached, and the feature is
simply 'unavailable' (not an error) when no Anthropic key is configured."""
from sqlalchemy import create_engine, text

from app.services import ai_analyst
from tests.test_assets import FAKE_NEWS_MIXED, _register_and_login, _stub_alpha_vantage


def test_clean_brief_enforces_citations_per_section():
    raw = {
        "hook": "H", "what_happening": "W", "takeaway": "T",
        "numbers": [{"title": "Rev", "text": "+5%", "sources": ["F"]}, {"title": "x", "text": "news number", "sources": ["N1"]}],
        "strengths": [{"title": "Profit", "text": "Profit grew", "sources": ["F"]}, {"title": "X", "text": "Made up", "sources": ["N99"]}],
        "risks": [{"title": "R", "text": f"risk {i}", "sources": ["N1"]} for i in range(5)],
        "plans": [{"title": "Plant", "text": "New plant", "sources": ["N1"]}, {"title": "N", "text": "Only numbers", "sources": ["F"]}],
        "world": [{"title": "Oil", "text": "Oil up", "sources": ["W1"]}, {"title": "no", "text": "no world source", "sources": ["F"]}],
        "why_price": [{"title": "Growth", "text": "Investors expect growth", "sources": ["V", "H"]}],
    }
    brief = ai_analyst.clean_brief(raw, {"P", "F", "V", "H", "N1", "W1"})
    assert [p["text"] for p in brief["numbers"]] == ["+5%"]
    assert [p["text"] for p in brief["strengths"]] == ["Profit grew"]
    assert len(brief["risks"]) == 3
    assert [p["text"] for p in brief["plans"]] == ["New plant"]
    assert [p["text"] for p in brief["world"]] == ["Oil up"]
    assert brief["hook"] == "H" and brief["takeaway"] == "T"
    assert brief["version"] == ai_analyst.BRIEF_VERSION


def test_brief_unavailable_without_key(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'ai1@example.com')}"}
    detail = client.post("/api/assets/AAPL/refresh", headers=headers).json()
    assert detail["ai_available"] is False
    assert client.get("/api/assets/AAPL/brief", headers=headers).json() == {"available": False, "brief": None}


def test_brief_generated_with_sources_then_cached(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    monkeypatch.setattr(ai_analyst, "ping", lambda key: True)
    from datetime import datetime, timedelta

    from app.services import news_feed_client
    monkeypatch.setattr(news_feed_client, "fetch_world_news", lambda lang=None, limit=25: [
        {"headline": "Oil jumps as refineries shut", "source": "Reuters", "url": "https://w/1",
         "publish_date": datetime.utcnow() - timedelta(hours=2), "language": "en"}])
    email = "aiadmin@example.com"
    token = _register_and_login(client, email)
    engine = create_engine("sqlite:///./test_basira.db")
    with engine.begin() as conn:
        conn.execute(text("UPDATE users SET role = 'admin' WHERE email = :e"), {"e": email})
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(
        "/api/admin/data-sources",
        json={"provider_name": "Anthropic", "api_key": "sk-test", "endpoint_url": "https://api.anthropic.com"},
        headers=headers,
    ).status_code == 201
    client.post("/api/assets/AAPL/refresh", headers=headers)

    calls = []

    def fake_call(api_key, model, system, user, tool, max_tokens):
        if tool["name"] == "tag_sectors":  # world-news sector tagging, tested separately
            return {"items": []}
        calls.append(user)
        assert "[N1]" in user and "[F]" in user  # grounded context was sent
        return {
            "hook": "وش صاير؟", "what_happening": "ملخص", "takeaway": "الخلاصة",
            "numbers": [{"title": "الإيرادات", "text": "100 مليون", "sources": ["F"]}],
            "strengths": [{"title": "أرباح", "text": "نمو الأرباح", "sources": ["F", "N1"]}],
            "plans": [{"title": "خطة", "text": "خطة", "sources": ["N1"]}],
            "risks": [{"title": "تحقيق", "text": "تحقيق تنظيمي", "sources": ["N2"]}, {"title": "x", "text": "مختلق", "sources": ["N42"]}],
            "world": [{"title": "النفط", "text": "أسعار النفط", "sources": ["W1"]}],
            "why_price": [{"title": "توقعات", "text": "السوق يتوقع نمواً", "sources": ["H", "N1"]}],
        }

    monkeypatch.setattr(ai_analyst, "_call_tool", fake_call)
    first = client.get("/api/assets/AAPL/brief?lang=ar", headers=headers).json()
    assert first["available"] and first["cached"] is False
    brief = first["brief"]
    assert [c["text"] for c in brief["risks"]] == ["تحقيق تنظيمي"]
    assert brief["sources"]["N1"]["url"].startswith("https://example.com/")
    assert brief["why_price"] == [{"title": "توقعات", "text": "السوق يتوقع نمواً", "sources": ["H", "N1"]}]
    assert "[H]" in calls[0] and "[W1]" in calls[0]
    assert brief["world"][0]["sources"] == ["W1"] and brief["sources"]["W1"]["type"] == "world"

    second = client.get("/api/assets/AAPL/brief?lang=ar", headers=headers).json()
    assert second["cached"] is True and len(calls) == 1


def test_ai_key_found_whatever_the_provider_name(client, monkeypatch):
    from app.database import get_db
    from app.main import app
    from app.models.data_source import DataSource
    from app.services.asset_ingestion import resolve_ai_key

    db = next(app.dependency_overrides[get_db]())
    db.add(DataSource(provider_name="Claude API", api_key=" sk-ant-123 ", endpoint_url="x", status="active"))
    db.commit()
    assert resolve_ai_key(db) == "sk-ant-123"
