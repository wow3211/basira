from sqlalchemy import create_engine, text

from app.api.routes import data_sources as data_sources_routes


def _promote_to_admin(email: str):
    engine = create_engine("sqlite:///./test_basira.db")
    with engine.connect() as conn:
        conn.execute(text("UPDATE users SET role = 'admin' WHERE email = :email"), {"email": email})
        conn.commit()


def _register_and_login(client, email, password="s3cret123"):
    client.post("/api/auth/register", json={"full_name": "Admin", "email": email, "password": password})
    login = client.post("/api/auth/login", data={"username": email, "password": password})
    return login.json()["access_token"]


def test_configure_and_list_data_source(client, monkeypatch):
    # Configuring "Alpha Vantage" now triggers a real validation ping
    # (av.ping) - stub it so this test doesn't depend on network access or a
    # real key, same idea as the rest of the suite mocking external calls.
    monkeypatch.setattr(data_sources_routes.av, "ping", lambda api_key: True)

    email = "dsadmin@example.com"
    token = _register_and_login(client, email)
    _promote_to_admin(email)
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/api/admin/data-sources",
        json={
            "provider_name": "Alpha Vantage",
            "api_key": "demo-key-123",
            "endpoint_url": "https://www.alphavantage.co/query",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["provider_name"] == "Alpha Vantage"
    assert body["status"] == "active"
    assert "api_key" not in body  # never exposed in responses

    listed = client.get("/api/admin/data-sources", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_invalid_api_key_rejected(client):
    email = "dsadmin2@example.com"
    token = _register_and_login(client, email)
    _promote_to_admin(email)
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/api/admin/data-sources",
        json={"provider_name": "Yahoo Finance", "api_key": "   ", "endpoint_url": "https://example.com"},
        headers=headers,
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Invalid API key"


def test_longer_provider_name_is_validated_and_the_newest_key_is_used(client, monkeypatch):
    """An admin may name the key "Alpha Vantage Premium": it must be checked
    with Alpha Vantage and then used instead of an older "Alpha Vantage" key."""
    from app.database import get_db
    from app.main import app
    from app.services import alpha_vantage_client as av
    from app.services.asset_ingestion import _resolve_api_key
    from tests.test_admin_users import _promote_to_admin, _register_and_login

    token = _register_and_login(client, "keys-admin@example.com")
    _promote_to_admin("keys-admin@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    pinged = []
    monkeypatch.setattr(av, "ping", lambda key: pinged.append(key) or key != "bad-key")

    assert client.post("/api/admin/data-sources", json={"provider_name": "Alpha Vantage", "api_key": "free-key",
                                                         "endpoint_url": "https://www.alphavantage.co/query"}, headers=headers).status_code == 201
    assert client.post("/api/admin/data-sources", json={"provider_name": "Alpha Vantage Premium", "api_key": "bad-key",
                                                         "endpoint_url": "https://www.alphavantage.co/query"}, headers=headers).status_code == 400
    assert client.post("/api/admin/data-sources", json={"provider_name": "Alpha Vantage Premium", "api_key": "paid-key",
                                                         "endpoint_url": "https://www.alphavantage.co/query"}, headers=headers).status_code == 201
    assert pinged == ["free-key", "bad-key", "paid-key"]
    db = next(app.dependency_overrides[get_db]())
    assert _resolve_api_key(db, "") == "paid-key"
