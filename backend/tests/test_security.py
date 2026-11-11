"""Server-side protections: input validation, admin lock-out, sign-in
throttling and the per-user limits that protect the shared data/AI quota."""

from tests.test_admin_users import _promote_to_admin, _register_and_login
from tests.test_assets import _stub_alpha_vantage


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_rejects_short_password_and_empty_name(client):
    short = client.post("/api/auth/register", json={"full_name": "A User", "email": "short@example.com", "password": "1234567"})
    assert short.status_code == 422
    blank = client.post("/api/auth/register", json={"full_name": "   ", "email": "blank@example.com", "password": "s3cret123"})
    assert blank.status_code == 422
    ok = client.post("/api/auth/register", json={"full_name": "  A   User ", "email": "ok@example.com", "password": "s3cret123"})
    assert ok.status_code == 201
    assert ok.json()["full_name"] == "A User"


def test_admin_cannot_create_user_with_short_password(client):
    token = _register_and_login(client, "sec-admin1@example.com")
    _promote_to_admin("sec-admin1@example.com")
    resp = client.post(
        "/api/admin/users",
        json={"full_name": "Weak", "email": "weak@example.com", "role": "user", "password": "1"},
        headers=_auth(token),
    )
    assert resp.status_code == 422


def test_admin_cannot_delete_own_account(client):
    token = _register_and_login(client, "sec-admin2@example.com")
    _promote_to_admin("sec-admin2@example.com")
    me = client.get("/api/auth/me", headers=_auth(token)).json()
    resp = client.delete(f"/api/admin/users/{me['id']}", headers=_auth(token))
    assert resp.status_code == 400
    assert client.get("/api/auth/me", headers=_auth(token)).status_code == 200


def test_admin_can_delete_another_admin_so_one_always_remains(client):
    """Self-deletion is blocked, so the admin who deletes always stays:
    the system can never end up without an admin."""
    token = _register_and_login(client, "sec-admin3@example.com")
    _promote_to_admin("sec-admin3@example.com")
    other = client.post(
        "/api/admin/users",
        json={"full_name": "Second Admin", "email": "sec-admin4@example.com", "role": "admin", "password": "s3cret123"},
        headers=_auth(token),
    ).json()
    assert client.delete(f"/api/admin/users/{other['id']}", headers=_auth(token)).status_code == 204
    admins = [u for u in client.get("/api/admin/users", headers=_auth(token)).json() if u["role"] == "admin"]
    assert any(u["email"] == "sec-admin3@example.com" for u in admins)


def test_repeated_failed_logins_are_blocked(client):
    client.post("/api/auth/register", json={"full_name": "Lock Me", "email": "lock@example.com", "password": "s3cret123"})
    for _ in range(8):
        bad = client.post("/api/auth/login", data={"username": "lock@example.com", "password": "wrong-password"})
        assert bad.status_code == 401
    blocked = client.post("/api/auth/login", data={"username": "lock@example.com", "password": "s3cret123"})
    assert blocked.status_code == 429


def test_successful_login_clears_failed_attempts(client):
    client.post("/api/auth/register", json={"full_name": "Clear Me", "email": "clear@example.com", "password": "s3cret123"})
    for _ in range(5):
        client.post("/api/auth/login", data={"username": "clear@example.com", "password": "wrong-password"})
    assert client.post("/api/auth/login", data={"username": "clear@example.com", "password": "s3cret123"}).status_code == 200
    for _ in range(7):
        client.post("/api/auth/login", data={"username": "clear@example.com", "password": "wrong-password"})
    assert client.post("/api/auth/login", data={"username": "clear@example.com", "password": "s3cret123"}).status_code == 200


def test_user_refresh_is_limited_per_day_but_admin_is_not(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    user = _register_and_login(client, "quota-user@example.com")
    for _ in range(10):
        assert client.post("/api/assets/AAPL/refresh", headers=_auth(user)).status_code == 200
    assert client.post("/api/assets/AAPL/refresh", headers=_auth(user)).status_code == 429

    admin = _register_and_login(client, "quota-admin@example.com")
    _promote_to_admin("quota-admin@example.com")
    for _ in range(12):
        assert client.post("/api/assets/AAPL/refresh", headers=_auth(admin)).status_code == 200


def test_ai_regeneration_has_a_cooldown_for_users(client, monkeypatch):
    _stub_alpha_vantage(monkeypatch)
    user = _register_and_login(client, "regen-user@example.com")
    client.post("/api/assets/AAPL/refresh", headers=_auth(user))
    # reading the cached report is never limited
    for _ in range(3):
        assert client.get("/api/assets/AAPL/brief", headers=_auth(user)).status_code == 200
    assert client.get("/api/assets/AAPL/brief?force=true", headers=_auth(user)).status_code == 200
    again = client.get("/api/assets/AAPL/brief?force=true", headers=_auth(user))
    assert again.status_code == 429
    assert client.get("/api/market/crises?force=true", headers=_auth(user)).status_code == 429


def test_unsafe_settings_are_reported(monkeypatch):
    from app import config

    monkeypatch.setattr(config.settings, "secret_key", config.DEFAULT_SECRET_KEY)
    monkeypatch.setattr(config.settings, "database_url", "sqlite:///./x.db")
    assert len(config.unsafe_settings()) == 2
    monkeypatch.setattr(config.settings, "secret_key", "a-long-random-value")
    monkeypatch.setattr(config.settings, "database_url", "postgresql://u:p@h/db")
    assert config.unsafe_settings() == []
