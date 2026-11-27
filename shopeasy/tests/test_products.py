from tests.helpers import create_product


def test_admin_creates_product(client, admin):
    product = create_product(client, admin, "Lamp", 19.99, 7, description="LED lamp")
    assert product["price"] == 19.99
    assert product["stock"] == 7
    assert product["is_active"] is True


def test_customer_and_anonymous_cannot_manage_products(client, alice):
    body = {"name": "Hack", "price": 1, "stock": 1}
    assert client.post("/api/admin/products", json=body, headers=alice).status_code == 403
    assert client.post("/api/admin/products", json=body).status_code == 401
    assert client.get("/api/admin/stats", headers=alice).status_code == 403


def test_invalid_products_rejected(client, admin):
    url = "/api/admin/products"
    for bad in (
        {"name": "x", "price": 0, "stock": 1},
        {"name": "x", "price": -5, "stock": 1},
        {"name": "x", "price": 10.999, "stock": 1},
        {"name": "x", "price": 10, "stock": -1},
        {"name": "", "price": 10, "stock": 1},
    ):
        assert client.post(url, json=bad, headers=admin).status_code == 422, bad


def test_public_catalog_needs_no_login(client, admin):
    create_product(client, admin, "Lamp")
    res = client.get("/api/products")
    assert res.status_code == 200
    assert [p["name"] for p in res.json()] == ["Lamp"]


def test_search_filter_and_sort(client, admin):
    create_product(client, admin, "Red Shirt", 20, 5, description="cotton")
    create_product(client, admin, "Blue Jeans", 50, 0)
    create_product(client, admin, "Green Hat", 10, 3)

    def names(**params):
        res = client.get("/api/products", params=params)
        assert res.status_code == 200
        return [p["name"] for p in res.json()]

    assert sorted(names()) == ["Blue Jeans", "Green Hat", "Red Shirt"]
    assert names(search="shirt") == ["Red Shirt"]
    assert names(search="cotton") == ["Red Shirt"]
    assert sorted(names(in_stock=True)) == ["Green Hat", "Red Shirt"]
    assert sorted(names(min_price=15, max_price=60)) == ["Blue Jeans", "Red Shirt"]
    assert names(sort="price_asc") == ["Green Hat", "Red Shirt", "Blue Jeans"]
    assert names(sort="price_desc") == ["Blue Jeans", "Red Shirt", "Green Hat"]
    assert names(sort="name") == ["Blue Jeans", "Green Hat", "Red Shirt"]


def test_pagination(client, admin):
    for i in range(5):
        create_product(client, admin, f"Item {i}")
    assert len(client.get("/api/products", params={"limit": 2}).json()) == 2
    assert len(client.get("/api/products", params={"skip": 4, "limit": 2}).json()) == 1


def test_admin_updates_product(client, admin):
    product = create_product(client, admin, "Lamp", 10, 5)
    url = f"/api/admin/products/{product['id']}"
    res = client.patch(url, json={"price": 12.5, "stock": 9}, headers=admin)
    assert res.status_code == 200
    assert res.json()["price"] == 12.5
    assert res.json()["stock"] == 9
    assert res.json()["name"] == "Lamp"  # untouched
    assert client.patch(url, json={"name": None}, headers=admin).status_code == 422
    assert client.patch(url, json={"stock": -1}, headers=admin).status_code == 422


def test_hidden_product_disappears_from_shop_but_not_from_admin(client, admin):
    product = create_product(client, admin, "Old Lamp")
    assert client.delete(f"/api/admin/products/{product['id']}", headers=admin).status_code == 204

    assert client.get("/api/products").json() == []
    assert client.get(f"/api/products/{product['id']}").status_code == 404
    admin_list = client.get("/api/admin/products", headers=admin).json()
    assert admin_list[0]["is_active"] is False


def test_unknown_product_404(client):
    assert client.get("/api/products/999").status_code == 404
