"""Basira assistant: the tool loop, the source check, the limits and the gates.
Claude is replaced by a scripted fake, so the tests never call the internet."""

from app.config import settings
from app.services import chat_assistant
from tests.test_assets import _register_and_login, _stub_alpha_vantage


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


class FakeClaude:
    """Answers each API call with the next scripted reply and records the requests."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, api_key, payload):
        self.requests.append(payload)
        return {"content": self.replies.pop(0)}


def tool(name, args, call_id="t1"):
    return {"type": "tool_use", "id": call_id, "name": name, "input": args}


def _setup(client, monkeypatch, email, fake):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, email)
    client.post("/api/assets/AAPL/refresh", headers=_auth(token))
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(chat_assistant, "_post", fake)
    return token


def test_answer_uses_stored_data_and_keeps_only_real_sources(client, monkeypatch):
    fake = FakeClaude(
        [tool("get_stock", {"ticker": "aapl"})],
        [tool("reply", {"text": "Apple's current ratio is shown on its statement [AAPL:F].",
                        "sources": ["AAPL:F", "AAPL:N99", "MSFT:F"]}, "t2")],
    )
    token = _setup(client, monkeypatch, "chat1@example.com", fake)
    body = client.post("/api/chat", json={"message": "How healthy is Apple?", "lang": "en"}, headers=_auth(token)).json()
    assert body["available"] and body["grounded"]
    assert [s["id"] for s in body["sources"]] == ["AAPL:F"]  # invented IDs are dropped
    assert body["sources"][0]["page"] == "/dashboard?ticker=AAPL"
    assert "[AAPL:F]" not in body["answer"]
    assert body["tools"] == ["get_stock"]
    # the second request carried the stored data back to the model, with ticker-prefixed IDs
    sent = fake.requests[1]["messages"][-1]["content"][0]
    assert sent["type"] == "tool_result" and "[AAPL:F]" in sent["content"]


def test_unknown_stock_is_not_fetched_from_the_provider(client, monkeypatch):
    fake = FakeClaude(
        [tool("get_stock", {"ticker": "RKLB"})],
        [tool("reply", {"text": "RKLB is not in Basira yet. Open it in the analysis page.", "sources": []}, "t2")],
    )
    token = _setup(client, monkeypatch, "chat2@example.com", fake)
    from app.services import alpha_vantage_client

    monkeypatch.setattr(alpha_vantage_client, "get_company_overview", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no fetch")))
    body = client.post("/api/chat", json={"message": "Tell me about RKLB", "lang": "en"}, headers=_auth(token)).json()
    assert body["grounded"] is False and body["sources"] == []
    result = fake.requests[1]["messages"][-1]["content"][0]["content"]
    assert "not stored" in result


def test_concept_question_and_plain_text_answer(client, monkeypatch):
    fake = FakeClaude([{"type": "text", "text": "P/E means price divided by earnings per share."}])
    token = _setup(client, monkeypatch, "chat3@example.com", fake)
    body = client.post("/api/chat", json={"message": "What is P/E?", "lang": "en"}, headers=_auth(token)).json()
    assert body["answer"].startswith("P/E means") and body["grounded"] is False


def test_find_stocks_by_arabic_name_and_page_ticker_hint(client, monkeypatch):
    fake = FakeClaude(
        [tool("find_stocks", {"query": "ابل"})],
        [tool("reply", {"text": "لقيت أبل.", "sources": []}, "t2")],
    )
    token = _setup(client, monkeypatch, "chat4@example.com", fake)
    client.post("/api/chat", json={"message": "وش عندكم عن ابل؟", "lang": "ar", "ticker": "AAPL"}, headers=_auth(token))
    assert "AAPL" in fake.requests[0]["system"]  # the open stock is mentioned to the model
    found = fake.requests[1]["messages"][-1]["content"][0]["content"]
    assert "AAPL" in found


def test_history_is_cleaned_and_the_loop_is_bounded(client, monkeypatch):
    fake = FakeClaude(*[[tool("find_stocks", {"query": "x"}, f"t{i}")] for i in range(chat_assistant.MAX_STEPS)])
    token = _setup(client, monkeypatch, "chat5@example.com", fake)
    history = [{"role": "assistant", "content": "hello"}, {"role": "user", "content": "hi"}, {"role": "user", "content": "again"}]
    resp = client.post("/api/chat", json={"message": "loop", "history": history, "lang": "en"}, headers=_auth(token))
    assert resp.status_code == 502  # never answered: stopped after MAX_STEPS rounds
    first = fake.requests[0]["messages"]
    assert first[0]["role"] == "user" and len(first) == 1  # leading assistant turn dropped, user turns merged
    assert len(fake.requests) == chat_assistant.MAX_STEPS


def test_daily_limit_validation_and_missing_key(client, monkeypatch):
    replies = [[tool("reply", {"text": "ok", "sources": []}, f"t{i}")] for i in range(25)]
    token = _setup(client, monkeypatch, "chat6@example.com", FakeClaude(*replies))
    assert client.post("/api/chat", json={"message": "x" * 1001}, headers=_auth(token)).status_code == 422
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    from app.core import limits

    ok = 0
    for _ in range(21):
        # skip the 3-second cooldown between questions in the test
        for key in list(limits._events):
            if key[1] == "chat":
                limits._events[key] = [t - 5 for t in limits._events[key]]
        r = client.post("/api/chat", json={"message": "hi"}, headers=_auth(token))
        ok += r.status_code == 200
    assert ok == 20 and r.status_code == 429
    from app.api.routes import chat as chat_route

    monkeypatch.setattr(chat_route, "resolve_ai_key", lambda db: None)
    assert client.post("/api/chat", json={"message": "hi"}, headers=_auth(token)).json() == {"available": False}
