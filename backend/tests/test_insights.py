"""Admin search report: what is logged, how repeats are counted, the report numbers."""
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.search_event import SearchEvent
from app.services import search_log
from tests.test_assets import FAKE_NEWS_MIXED, _register_and_login, _stub_alpha_vantage
from tests.test_market import _admin_with_key

DB = "sqlite:///./test_basira.db"


def _events(rows):
    with Session(create_engine(DB)) as db:
        db.add_all(rows)
        db.commit()


def test_report_counts_and_ranks(client):
    now = datetime.utcnow()
    ev = lambda t, u, days_ago, kind="view": SearchEvent(user_id=None if u is None else u, kind=kind, ticker=t,
                                                          created_at=now - timedelta(days=days_ago, hours=1))
    _events([ev("2222.SR", "u1", 1), ev("2222.SR", "u2", 2), ev("2222.SR", "u3", 3, "fetch"),
             ev("AAPL", "u1", 1), ev("AAPL", "u1", 5),
             ev("NVDA", "u2", 40),  # previous period
             SearchEvent(user_id="u1", kind="query", query="Bahri Co", found=False, created_at=now - timedelta(days=1)),
             SearchEvent(user_id="u2", kind="query", query="bahri co", found=False, created_at=now - timedelta(days=2)),
             SearchEvent(user_id="u2", kind="query", query="apple", found=True, ticker="AAPL", created_at=now - timedelta(days=2))])
    with Session(create_engine(DB)) as db:
        r = search_log.report(db, days=30, now=now)
    assert [s["ticker"] for s in r["top_stocks"]] == ["2222.SR", "AAPL"]
    top = r["top_stocks"][0]
    assert top["count"] == 3 and top["users"] == 3 and top["first_time_fetches"] == 1 and top["market"] == "saudi"
    t = r["totals"]
    assert t["lookups"] == 5 and t["lookups_prev"] == 1 and round(t["change_pct"]) == 400
    assert t["stocks"] == 2 and t["queries"] == 3 and t["not_found"] == 2
    assert r["markets"] == {"us": 2, "saudi": 3}
    assert r["not_found"] == [{"query": "bahri co", "count": 2}]
    assert len(r["daily"]) == 30 and sum(d["count"] for d in r["daily"]) == 5


def test_lookups_logged_once_per_half_hour_and_report_is_admin_only(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    user = {"Authorization": f"Bearer {_register_and_login(client, 'ins1@example.com')}"}
    client.post("/api/assets/AAPL/refresh", headers=user)       # first time: fetch
    client.get("/api/assets/AAPL", headers=user)                 # reload right after: not counted again
    client.get("/api/assets/resolve?q=zzqq%20unknown&remote=false", headers=user)  # typing: not logged
    assert client.get("/api/admin/insights/searches", headers=user).status_code == 403

    admin = _admin_with_key(client, monkeypatch, "ins2@example.com")
    client.get("/api/assets/AAPL", headers=admin)                # another user: counted
    client.get("/api/assets/resolve?q=apple&remote=true", headers=admin)  # explicit search: logged as found
    body = client.get("/api/admin/insights/searches?days=7", headers=admin).json()
    assert body["days"] == 7
    aapl = body["top_stocks"][0]
    assert aapl["ticker"] == "AAPL" and aapl["count"] == 2 and aapl["users"] == 2 and aapl["first_time_fetches"] == 1
    assert body["totals"]["queries"] == 1 and body["totals"]["not_found"] == 0


def test_logging_never_breaks_the_page(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch, news=FAKE_NEWS_MIXED)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 'ins3@example.com')}"}

    def broken(*a, **k):
        raise RuntimeError("db down")

    monkeypatch.setattr(search_log.SearchEvent, "__init__", broken)
    assert client.post("/api/assets/AAPL/refresh", headers=headers).status_code == 200
