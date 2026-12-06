import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = "sqlite:///./test_basira.db"


@pytest.fixture()
def client():
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c

    Base.metadata.drop_all(bind=engine)
    app.dependency_overrides.clear()
    if os.path.exists("test_basira.db"):
        os.remove("test_basira.db")


@pytest.fixture(autouse=True)
def _no_extra_network(monkeypatch):
    """The newer optional sources (cash flow, Wikidata CEO, Saudi news feed,
    Claude) must never reach the network in tests; individual tests replace
    these stubs when they want to exercise them."""
    from app.core import limits

    limits.reset()  # usage limits are kept in memory; start every test clean
    from app.services import quote_service

    quote_service.clear()
    from app.services import sector_leaders

    sector_leaders.reset()
    from app.config import settings
    monkeypatch.setattr(settings, "alpha_vantage_premium", False)
    from app.services import alpha_vantage_client, news_feed_client, wikidata_client

    monkeypatch.setattr(alpha_vantage_client, "get_cash_flow_history", lambda symbol, key, years=4: [])
    monkeypatch.setattr(alpha_vantage_client, "get_weekly_history", lambda symbol, key: [])
    from app.services import sahmk_client
    monkeypatch.setattr(sahmk_client, "get_long_history", lambda code, key, years=5: [])
    monkeypatch.setattr(wikidata_client, "get_ceo", lambda ticker: None)
    monkeypatch.setattr(news_feed_client, "fetch_saudi_news", lambda name_ar, name_en, code, limit=20: [])
    monkeypatch.setattr(news_feed_client, "fetch_world_news", lambda lang=None, limit=25: [])
    from app.services import sec_client
    monkeypatch.setattr(sec_client, "fetch_concept", lambda cik, tag: None)
    monkeypatch.setattr(settings, "anthropic_api_key", "")
