def register_and_login(client, username: str) -> dict:
    creds = {"username": username, "password": "password123"}
    res = client.post("/api/auth/register", json=creds)
    assert res.status_code == 201, res.text
    res = client.post("/api/auth/login", data=creds)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def create_product(client, admin, name="Laptop", price=100, stock=10, **extra) -> dict:
    body = {"name": name, "price": price, "stock": stock, **extra}
    res = client.post("/api/admin/products", json=body, headers=admin)
    assert res.status_code == 201, res.text
    return res.json()


def add_to_cart(client, headers, product_id: int, quantity: int = 1) -> dict:
    res = client.post("/api/cart/items", json={"product_id": product_id, "quantity": quantity},
                      headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def checkout(client, headers):
    return client.post("/api/orders", headers=headers)


def stock_of(client, product_id: int) -> int:
    return client.get(f"/api/products/{product_id}").json()["stock"]
