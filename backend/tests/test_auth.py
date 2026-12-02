def test_register_login_and_me(client):
    body = {"email": "Asha@Example.com", "full_name": "Asha", "password": "password123"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409

    login = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "password123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "asha@example.com"


def test_login_wrong_password(client):
    client.post("/api/auth/register", json={"email": "b@example.com", "full_name": "B", "password": "password123"})
    assert client.post("/api/auth/login", json={"email": "b@example.com", "password": "nope-nope"}).status_code == 401


def test_documents_require_auth(client):
    assert client.get("/api/documents").status_code == 401


def test_token_rejected_when_user_id_belongs_to_another_account(client):
    """After a database reset ids restart; an old token must not unlock the new owner of that id."""
    from app.core.security import create_access_token

    new_user = client.post("/api/auth/register",
                           json={"email": "new@example.com", "full_name": "N", "password": "password123"}).json()
    stale = create_access_token(new_user["user"]["id"], "someone-else@example.com")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {stale}"}).status_code == 401
