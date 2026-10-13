"""UC06 - Manage Watchlist."""

from tests.test_assets import _register_and_login, _stub_alpha_vantage


def _setup(client, monkeypatch, email):
    _stub_alpha_vantage(monkeypatch)
    token = _register_and_login(client, email)
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/assets/AAPL/refresh", headers=headers)
    return headers


def test_empty_watchlist_by_default(client, monkeypatch):
    headers = _setup(client, monkeypatch, "wl1@example.com")
    resp = client.get("/api/watchlist", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


def test_add_list_and_remove(client, monkeypatch):
    headers = _setup(client, monkeypatch, "wl2@example.com")

    added = client.post("/api/watchlist/aapl", headers=headers)
    assert added.status_code == 201
    assert added.json()["ticker"] == "AAPL"
    assert added.json()["latest_close"] == 194.0

    listed = client.get("/api/watchlist", headers=headers).json()
    assert [i["ticker"] for i in listed] == ["AAPL"]

    removed = client.delete("/api/watchlist/AAPL", headers=headers)
    assert removed.status_code == 204
    assert client.get("/api/watchlist", headers=headers).json() == []


def test_adding_twice_is_rejected_without_duplicating(client, monkeypatch):
    headers = _setup(client, monkeypatch, "wl3@example.com")
    client.post("/api/watchlist/AAPL", headers=headers)
    second = client.post("/api/watchlist/AAPL", headers=headers)
    assert second.status_code == 409
    assert second.json()["detail"] == "Already in your watchlist"
    assert len(client.get("/api/watchlist", headers=headers).json()) == 1


def test_unknown_ticker_and_not_in_list(client, monkeypatch):
    headers = _setup(client, monkeypatch, "wl4@example.com")
    assert client.post("/api/watchlist/ZZZZ", headers=headers).status_code == 404
    assert client.delete("/api/watchlist/AAPL", headers=headers).status_code == 404


def test_watchlists_are_private_per_user(client, monkeypatch):
    headers_a = _setup(client, monkeypatch, "wl5@example.com")
    client.post("/api/watchlist/AAPL", headers=headers_a)
    token_b = _register_and_login(client, "wl6@example.com")
    headers_b = {"Authorization": f"Bearer {token_b}"}
    assert client.get("/api/watchlist", headers=headers_b).json() == []


def test_watchlist_requires_authentication(client):
    assert client.get("/api/watchlist").status_code == 401
