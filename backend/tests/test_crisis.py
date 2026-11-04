"""Crisis radar: past behaviour from price history, cleaning of the AI answer, endpoint."""
from datetime import date, datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.asset import Stock
from app.models.company_insight import CompanyInsight
from app.services import ai_analyst, crisis_radar, news_feed_client
from tests.test_assets import _register_and_login
from tests.test_market import _admin_with_key


def _weekly(start: str, closes: list[float], weeks_before: int = 4):
    s = date.fromisoformat(start)
    pts = [{"date": (s - timedelta(weeks=weeks_before - i)).isoformat(), "close": 100.0} for i in range(weeks_before)]
    pts += [{"date": (s + timedelta(weeks=i + 1)).isoformat(), "close": c} for i, c in enumerate(closes)]
    return pts


def test_past_behaviour_drop_and_recovery():
    closes = [95, 85, 75, 70, 72] + [80 + i for i in range(20)] + [101] + [105] * 40
    h = crisis_radar.past_behaviour(_weekly("2020-02-19", closes), "2020-02-19")
    assert round(h["max_drop"]) == -30 and h["weeks_to_recover"] == 26
    assert h["change_1m"] < 0 and h["change_1y"] > 0


def test_past_behaviour_for_a_winner_and_missing_data():
    h = crisis_radar.past_behaviour(_weekly("2023-11-17", [110, 125, 140] + [130] * 60), "2023-11-17")
    assert h["max_drop"] == 0.0 and h["weeks_to_recover"] == 0 and round(h["max_rise_6m"]) == 40
    assert crisis_radar.past_behaviour(_weekly("2023-11-17", [101, 102]), "2023-11-17") is None  # too little data
    assert crisis_radar.past_behaviour([], "2023-11-17") is None


def test_clean_radar_keeps_only_grounded_items():
    raw = {"events": [
        {"title": "Red Sea attacks", "kind": "shipping", "scope": "regional", "summary": "Ships avoid the Red Sea.",
         "sources": ["W1", "W9"], "similar_past": "redsea_2023",
         "hurt": [{"ticker": "dal", "why": "jet fuel"}, {"ticker": "XYZ", "why": "made up"}, {"ticker": "UAL", "why": ""}],
         "benefit": [{"ticker": "4030.SR", "why": "longer tanker routes"}, {"ticker": "DAL", "why": "both sides"}],
         "decision_points": [{"text": "Ceasefire talks", "sources": ["W2"]}, {"text": "uncited", "sources": []}]},
        {"title": "No source", "kind": "x", "scope": "global", "summary": "", "sources": [], "hurt": [], "benefit": [],
         "decision_points": [], "similar_past": "none"},
    ]}
    out = ai_analyst.clean_radar(raw, {"W1", "W2"}, {"DAL", "UAL", "4030.SR"}, {"redsea_2023"})
    assert len(out["events"]) == 1
    ev = out["events"][0]
    assert ev["sources"] == ["W1"] and [c["ticker"] for c in ev["hurt"]] == ["DAL"]
    assert [c["ticker"] for c in ev["benefit"]] == ["4030.SR"] and len(ev["decision_points"]) == 1


def _world(lang=None, limit=25):
    now = datetime.utcnow()
    return [{"headline": h, "source": "Reuters", "url": f"https://w/{lang}/{i}", "publish_date": now - timedelta(hours=i + 1), "language": lg}
            for lg in ("en", "ar") for i, h in enumerate([f"Houthis attack tankers in Red Sea ({lg})", f"Senate to vote on Medicaid cuts ({lg})"])]


def test_radar_endpoint_with_history(client, monkeypatch):
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    headers = _admin_with_key(client, monkeypatch, "c1@example.com")
    with Session(create_engine("sqlite:///./test_basira.db")) as db:  # Bahri with stored weekly history
        bahri = Stock(ticker="4030.SR", asset_name="Bahri", sector="Transportation")
        db.add(bahri)
        db.flush()
        db.add(CompanyInsight(asset_id=bahri.id, price_history=_weekly("2023-11-17", [104, 115, 130] + [125] * 60)))
        db.commit()

    def fake_call(api_key, model, system, user, tool, max_tokens):
        if tool["name"] == "tag_sectors":
            return {"items": []}
        assert tool["name"] == "crisis_radar" and "4030.SR | Bahri" in user and "redsea_2023" in user
        return {"events": [{"title": "هجمات البحر الأحمر", "kind": "shipping", "scope": "regional", "summary": "السفن تتجنب البحر الأحمر.",
                            "sources": ["W1"], "similar_past": "redsea_2023", "sectors": ["industrials"],
                            "hurt": [{"ticker": "DAL", "why": "وقود الطائرات يرتفع"}],
                            "benefit": [{"ticker": "4030.SR", "why": "الرحلات أطول فأسعار نقل النفط ترتفع"}],
                            "decision_points": [{"text": "تصويت مجلس الشيوخ", "sources": ["W2"]}]}]}

    monkeypatch.setattr(ai_analyst, "_call_tool", fake_call)
    body = client.get("/api/market/crises?lang=ar", headers=headers).json()
    ev = body["radar"]["events"][0]
    assert ev["similar_past_label"] == "هجمات البحر الأحمر 2023"
    bahri = ev["benefit"][0]
    assert bahri["loaded"] is True and round(bahri["history"]["max_rise_6m"]) == 30
    assert ev["hurt"][0]["loaded"] is False and ev["hurt"][0]["history"] is None
    assert body["radar"]["sources"]["W1"]["url"]


def test_radar_without_key(client, monkeypatch):
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'c2@example.com')}"}
    body = client.get("/api/market/crises", headers=headers).json()
    assert body["available"] is False and len(body["past_crises"]) == 6


def test_clean_radar_sectors():
    raw = {"events": [{"title": "Oil shock", "kind": "energy", "scope": "global", "summary": "s", "sources": ["W1"],
                       "sectors": ["energy", "bogus"], "similar_past": "none", "decision_points": [],
                       "hurt": [{"ticker": "DAL", "why": "fuel", "sector": "industrials"}],
                       "benefit": [{"ticker": "XOM", "why": "price", "sector": "energy"}, {"ticker": "UAL", "why": "x", "sector": "nope"}]}]}
    ev = ai_analyst.clean_radar(raw, {"W1"}, {"DAL", "XOM", "UAL"}, set())["events"][0]
    assert ev["sectors"] == ["energy", "industrials", "macro"]  # company sectors are added; unknown -> macro
    assert ev["benefit"][1]["sector"] == "macro"


def test_balanced_headlines_cover_quiet_sectors(client):
    from app.models.market_news import MarketNews
    now = datetime.utcnow()
    with Session(create_engine("sqlite:///./test_basira.db")) as db:
        for i in range(40):  # a flood of tech headlines
            db.add(MarketNews(headline=f"AI chip story number {i} unique words {i * 7}", source="R", url=f"https://t/{i}",
                              publish_date=now - timedelta(minutes=i), language="en", sectors=["technology"]))
        db.add(MarketNews(headline="Drug price law passes Senate", source="R", url="https://h/1",
                          publish_date=now - timedelta(hours=20), language="en", sectors=["healthcare"]))
        db.commit()
        picked = crisis_radar.balanced_headlines(db, "en")
    assert any(p["url"] == "https://h/1" for p in picked) and len(picked) <= crisis_radar.MAX_HEADLINES


def test_radar_returns_sector_counts(client, monkeypatch):
    monkeypatch.setattr(news_feed_client, "fetch_world_news", _world)
    headers = _admin_with_key(client, monkeypatch, "c3@example.com")
    monkeypatch.setattr(ai_analyst, "_call_tool", lambda *a, **k: {"items": []} if a[4]["name"] == "tag_sectors" else {"events": [
        {"title": "T", "kind": "shipping", "scope": "regional", "summary": "s", "sources": ["W1"], "sectors": ["energy"],
         "similar_past": "none", "decision_points": [], "hurt": [{"ticker": "DAL", "why": "w", "sector": "industrials"}], "benefit": []}]})
    body = client.get("/api/market/crises?lang=ar", headers=headers).json()
    counts = {s["key"]: s["count"] for s in body["sectors"]}
    assert counts["energy"] == 1 and counts["industrials"] == 1 and counts["healthcare"] == 0
