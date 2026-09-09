def test_register_then_login(client):
    resp = client.post(
        "/api/auth/register",
        json={"full_name": "Rayan Alrajhi", "email": "rayan@example.com", "password": "s3cret123"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "rayan@example.com"
    assert body["role"] == "user"

    login = client.post(
        "/api/auth/login",
        data={"username": "rayan@example.com", "password": "s3cret123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert token

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "rayan@example.com"


def test_duplicate_registration_rejected(client):
    payload = {"full_name": "Fares Alsahli", "email": "fares@example.com", "password": "s3cret123"}
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/auth/register", json=payload)
    assert second.status_code == 400
    assert second.json()["detail"] == "User already exists"


def test_login_with_wrong_password_rejected(client):
    client.post(
        "/api/auth/register",
        json={"full_name": "Test User", "email": "wrongpw@example.com", "password": "correct-password"},
    )
    resp = client.post(
        "/api/auth/login", data={"username": "wrongpw@example.com", "password": "incorrect-password"}
    )
    assert resp.status_code == 401
