from tests.helpers import add_to_cart, checkout, create_product, stock_of


def test_checkout_creates_order_reduces_stock_and_clears_cart(client, admin, alice):
    laptop = create_product(client, admin, "Laptop", 999.99, 5)
    mouse = create_product(client, admin, "Mouse", 10, 20)
    add_to_cart(client, alice, laptop["id"], 2)
    add_to_cart(client, alice, mouse["id"], 1)

    res = checkout(client, alice)
    assert res.status_code == 201
    order = res.json()
    assert order["status"] == "pending"
    assert order["total"] == 2009.98
    assert [(i["product_name"], i["quantity"]) for i in order["items"]] == [("Laptop", 2), ("Mouse", 1)]

    assert stock_of(client, laptop["id"]) == 3
    assert stock_of(client, mouse["id"]) == 19
    assert client.get("/api/cart", headers=alice).json()["items"] == []


def test_checkout_with_empty_cart(client, alice):
    assert checkout(client, alice).status_code == 400


def test_last_item_cannot_be_sold_twice(client, admin, alice, bob):
    last = create_product(client, admin, "Last Phone", 500, 1)
    add_to_cart(client, alice, last["id"], 1)
    add_to_cart(client, bob, last["id"], 1)

    assert checkout(client, alice).status_code == 201
    res = checkout(client, bob)
    assert res.status_code == 409
    assert "Not enough stock" in res.json()["detail"]
    assert stock_of(client, last["id"]) == 0


def test_failed_checkout_changes_nothing(client, admin, alice):
    plenty = create_product(client, admin, "Plenty", 10, 50)
    scarce = create_product(client, admin, "Scarce", 10, 5)
    add_to_cart(client, alice, plenty["id"], 2)   # added first, so it is processed first
    add_to_cart(client, alice, scarce["id"], 3)
    client.patch(f"/api/admin/products/{scarce['id']}", json={"stock": 1}, headers=admin)

    assert checkout(client, alice).status_code == 409

    assert stock_of(client, plenty["id"]) == 50   # rolled back
    assert stock_of(client, scarce["id"]) == 1
    assert client.get("/api/orders", headers=alice).json() == []
    assert client.get("/api/cart", headers=alice).json()["item_count"] == 5  # cart kept


def test_hidden_product_blocks_checkout(client, admin, alice):
    lamp = create_product(client, admin, "Lamp")
    add_to_cart(client, alice, lamp["id"], 1)
    client.delete(f"/api/admin/products/{lamp['id']}", headers=admin)
    res = checkout(client, alice)
    assert res.status_code == 409
    assert "no longer available" in res.json()["detail"]


def test_order_keeps_price_from_purchase_time(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 5)
    add_to_cart(client, alice, lamp["id"], 2)
    order = checkout(client, alice).json()

    client.patch(f"/api/admin/products/{lamp['id']}", json={"price": 99, "name": "Fancy Lamp"}, headers=admin)
    fetched = client.get(f"/api/orders/{order['id']}", headers=alice).json()
    assert fetched["total"] == 20
    assert fetched["items"][0]["unit_price"] == 10
    assert fetched["items"][0]["product_name"] == "Lamp"


def test_pay_order(client, admin, alice):
    lamp = create_product(client, admin, "Lamp")
    add_to_cart(client, alice, lamp["id"])
    order = checkout(client, alice).json()

    res = client.post(f"/api/orders/{order['id']}/pay", headers=alice)
    assert res.status_code == 200
    assert res.json()["status"] == "paid"
    assert client.post(f"/api/orders/{order['id']}/pay", headers=alice).status_code == 409


def test_cancel_restores_stock(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 5)
    add_to_cart(client, alice, lamp["id"], 2)
    order = checkout(client, alice).json()
    assert stock_of(client, lamp["id"]) == 3

    res = client.post(f"/api/orders/{order['id']}/cancel", headers=alice)
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"
    assert stock_of(client, lamp["id"]) == 5
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=alice).status_code == 409


def test_users_only_see_their_own_orders(client, admin, alice, bob):
    lamp = create_product(client, admin, "Lamp")
    add_to_cart(client, alice, lamp["id"])
    order = checkout(client, alice).json()

    assert len(client.get("/api/orders", headers=alice).json()) == 1
    assert client.get("/api/orders", headers=bob).json() == []
    assert client.get(f"/api/orders/{order['id']}", headers=bob).status_code == 404
    assert client.post(f"/api/orders/{order['id']}/pay", headers=bob).status_code == 404
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=bob).status_code == 404


def test_admin_ships_and_delivers(client, admin, alice):
    lamp = create_product(client, admin, "Lamp")
    add_to_cart(client, alice, lamp["id"])
    order = checkout(client, alice).json()
    ship = f"/api/admin/orders/{order['id']}/status"

    # cannot ship before payment
    assert client.patch(ship, json={"status": "shipped"}, headers=admin).status_code == 409
    client.post(f"/api/orders/{order['id']}/pay", headers=alice)

    assert client.patch(ship, json={"status": "delivered"}, headers=admin).status_code == 409
    assert client.patch(ship, json={"status": "shipped"}, headers=admin).json()["status"] == "shipped"
    assert client.patch(ship, json={"status": "delivered"}, headers=admin).json()["status"] == "delivered"

    # shipped or delivered orders cannot be cancelled by the customer
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=alice).status_code == 409


def test_customer_cannot_change_order_status(client, admin, alice):
    lamp = create_product(client, admin, "Lamp")
    add_to_cart(client, alice, lamp["id"])
    order = checkout(client, alice).json()
    res = client.patch(f"/api/admin/orders/{order['id']}/status", json={"status": "shipped"}, headers=alice)
    assert res.status_code == 403


def test_admin_lists_all_orders_with_filter(client, admin, alice, bob):
    lamp = create_product(client, admin, "Lamp", 10, 10)
    for headers in (alice, bob):
        add_to_cart(client, headers, lamp["id"])
        checkout(client, headers)
    first = client.get("/api/admin/orders", headers=admin).json()
    assert {o["username"] for o in first} == {"alice", "bob"}
    client.post(f"/api/orders/{first[0]['id']}/pay", headers=alice if first[0]["username"] == "alice" else bob)
    paid = client.get("/api/admin/orders", params={"status": "paid"}, headers=admin).json()
    assert len(paid) == 1


def test_admin_stats(client, admin, alice):
    lamp = create_product(client, admin, "Lamp", 10, 100)
    create_product(client, admin, "Almost Gone", 5, 2)
    create_product(client, admin, "Plenty", 5, 500)

    def order(quantity):
        add_to_cart(client, alice, lamp["id"], quantity)
        return checkout(client, alice).json()["id"]

    paid_id = order(1)
    client.post(f"/api/orders/{paid_id}/pay", headers=alice)
    order(2)                                   # stays pending
    cancelled_id = order(3)
    client.post(f"/api/orders/{cancelled_id}/pay", headers=alice)
    client.post(f"/api/orders/{cancelled_id}/cancel", headers=alice)

    stats = client.get("/api/admin/stats", headers=admin).json()
    assert stats["revenue"] == 10  # only the paid order counts
    assert stats["orders_by_status"]["paid"] == 1
    assert stats["orders_by_status"]["pending"] == 1
    assert stats["orders_by_status"]["cancelled"] == 1
    assert [p["name"] for p in stats["low_stock"]] == ["Almost Gone"]
