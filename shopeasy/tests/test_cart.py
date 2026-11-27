from tests.helpers import add_to_cart, create_product


def test_add_to_cart_and_total(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 19.99, 10)
    cart = add_to_cart(client, alice, lamp["id"], 2)
    assert cart["item_count"] == 2
    assert cart["total"] == 39.98
    assert cart["items"][0]["name"] == "Lamp"
    assert cart["items"][0]["available"] is True


def test_adding_same_product_increases_quantity(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 10)
    add_to_cart(client, alice, lamp["id"], 2)
    cart = add_to_cart(client, alice, lamp["id"], 3)
    assert len(cart["items"]) == 1
    assert cart["items"][0]["quantity"] == 5


def test_cannot_add_more_than_stock(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 3)
    res = client.post("/api/cart/items", json={"product_id": lamp["id"], "quantity": 4}, headers=alice)
    assert res.status_code == 409
    add_to_cart(client, alice, lamp["id"], 2)
    res = client.post("/api/cart/items", json={"product_id": lamp["id"], "quantity": 2}, headers=alice)
    assert res.status_code == 409


def test_unknown_or_hidden_product_cannot_be_added(client, admin, alice):
    assert client.post("/api/cart/items", json={"product_id": 999}, headers=alice).status_code == 404
    lamp = create_product(client, admin, "Lamp")
    client.delete(f"/api/admin/products/{lamp['id']}", headers=admin)
    assert client.post("/api/cart/items", json={"product_id": lamp["id"]}, headers=alice).status_code == 404


def test_invalid_quantity_rejected(client, admin, alice):
    lamp = create_product(client, admin, "Lamp")
    res = client.post("/api/cart/items", json={"product_id": lamp["id"], "quantity": 0}, headers=alice)
    assert res.status_code == 422


def test_update_remove_and_clear(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 10)
    mug = create_product(client, admin, "Mug", 5, 10)
    add_to_cart(client, alice, lamp["id"], 1)
    add_to_cart(client, alice, mug["id"], 1)

    res = client.patch(f"/api/cart/items/{lamp['id']}", json={"quantity": 4}, headers=alice)
    assert res.status_code == 200
    assert res.json()["total"] == 45

    res = client.delete(f"/api/cart/items/{mug['id']}", headers=alice)
    assert [i["name"] for i in res.json()["items"]] == ["Lamp"]

    res = client.delete("/api/cart", headers=alice)
    assert res.json()["items"] == []
    assert res.json()["total"] == 0


def test_cart_update_errors(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 3)
    assert client.patch(f"/api/cart/items/{lamp['id']}", json={"quantity": 1}, headers=alice).status_code == 404
    add_to_cart(client, alice, lamp["id"], 1)
    assert client.patch(f"/api/cart/items/{lamp['id']}", json={"quantity": 9}, headers=alice).status_code == 409


def test_carts_are_private(client, admin, alice, bob):
    lamp = create_product(client, admin, "Lamp")
    add_to_cart(client, alice, lamp["id"], 2)
    assert client.get("/api/cart", headers=bob).json()["items"] == []
