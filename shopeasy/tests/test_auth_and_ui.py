from tests.helpers import register_and_login


def test_register_login_and_me(client):
    headers = register_and_login(client, "alice")
    res = client.get("/api/auth/me", headers=headers)
    assert res.status_code == 200
    assert res.json()["username"] == "alice"
    assert res.json()["is_admin"] is False


def test_duplicate_username(client):
    creds = {"username": "alice", "password": "password123"}
    assert client.post("/api/auth/register", json=creds).status_code == 201
    assert client.post("/api/auth/register", json=creds).status_code == 409


def test_wrong_password(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
    res = client.post("/api/auth/login", data={"username": "alice", "password": "wrongpass99"})
    assert res.status_code == 401
    assert res.json()["detail"] == "Incorrect username or password"


def test_register_cannot_make_admin(client):
    res = client.post("/api/auth/register",
                      json={"username": "sneaky", "password": "password123", "is_admin": True})
    assert res.status_code == 201
    assert res.json()["is_admin"] is False


def test_protected_routes_need_token(client):
    assert client.get("/api/cart").status_code == 401
    assert client.get("/api/orders").status_code == 401
    bad = {"Authorization": "Bearer not-a-real-token"}
    assert client.get("/api/cart", headers=bad).status_code == 401


def test_web_page_and_health(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "ShopEasy" in res.text
    assert client.get("/health").json() == {"status": "ok"}
