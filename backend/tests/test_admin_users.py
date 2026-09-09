from sqlalchemy import create_engine, text


def _promote_to_admin(email: str):
    """Test-only helper: flips a user's role to admin directly in the sqlite
    test DB file (there's no real admin yet to grant admin-track access
    otherwise - a real deployment seeds the first admin via a one-off script
    instead)."""
    engine = create_engine("sqlite:///./test_basira.db")
    with engine.connect() as conn:
        conn.execute(text("UPDATE users SET role = 'admin' WHERE email = :email"), {"email": email})
        conn.commit()


def _register_and_login(client, email, password="s3cret123", full_name="Test User"):
    client.post("/api/auth/register", json={"full_name": full_name, "email": email, "password": password})
    login = client.post("/api/auth/login", data={"username": email, "password": password})
    return login.json()["access_token"]


def test_non_admin_cannot_access_admin_routes(client):
    token = _register_and_login(client, "plainuser@example.com")
    resp = client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


def test_admin_can_add_view_and_delete_users(client):
    admin_email = "admin@example.com"
    admin_token = _register_and_login(client, admin_email)
    _promote_to_admin(admin_email)
    # token was issued before promotion but only carries the user id (sub),
    # not the role, so it's still valid - role is re-checked from the DB on
    # every request via require_admin -> get_current_user.
    headers = {"Authorization": f"Bearer {admin_token}"}

    # UC07 - Add User
    add_resp = client.post(
        "/api/admin/users",
        json={"full_name": "New Student", "email": "student@example.com", "role": "user", "password": "pw123456"},
        headers=headers,
    )
    assert add_resp.status_code == 201
    new_user_id = add_resp.json()["id"]

    # UC09 - View All Users
    list_resp = client.get("/api/admin/users", headers=headers)
    assert list_resp.status_code == 200
    emails = [u["email"] for u in list_resp.json()]
    assert "student@example.com" in emails
    assert admin_email in emails

    # UC08 - Delete User
    delete_resp = client.delete(f"/api/admin/users/{new_user_id}", headers=headers)
    assert delete_resp.status_code == 204

    list_after = client.get("/api/admin/users", headers=headers).json()
    assert "student@example.com" not in [u["email"] for u in list_after]


def test_add_user_with_duplicate_email_rejected(client):
    admin_email = "admin2@example.com"
    admin_token = _register_and_login(client, admin_email)
    _promote_to_admin(admin_email)
    headers = {"Authorization": f"Bearer {admin_token}"}

    resp = client.post(
        "/api/admin/users",
        json={"full_name": "Duplicate", "email": admin_email, "role": "user", "password": "pw123456"},
        headers=headers,
    )
    assert resp.status_code == 400
