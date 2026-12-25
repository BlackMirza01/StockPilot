def _make_supplier(client, headers):
    r = client.post(
        "/api/suppliers",
        headers=headers,
        json={"code": "SUP1", "name": "Test Supplier", "email": "s@example.com"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_po_receive_creates_movements(client, auth_headers, catalog):
    buyer = auth_headers("buyer")
    ops = auth_headers("operator")
    supplier = _make_supplier(client, buyer)
    p, wh = catalog["p1"], catalog["wh_a"]

    create = client.post(
        "/api/purchase-orders",
        headers=buyer,
        json={
            "supplier_id": supplier["id"],
            "warehouse_id": wh.id,
            "lines": [{"product_id": p.id, "quantity_ordered": 20, "unit_price": "4.50"}],
            "notes": "test po",
        },
    )
    assert create.status_code == 201, create.text
    po = create.json()
    assert po["status"] == "draft"
    line_id = po["lines"][0]["id"]

    for status in ("approved", "sent"):
        r = client.post(
            f"/api/purchase-orders/{po['id']}/status",
            headers=buyer,
            json={"status": status},
        )
        assert r.status_code == 200, r.text
        po = r.json()
    assert po["status"] == "sent"

    stock = client.get("/api/stock", headers=ops).json()
    on_order_row = next((x for x in stock if x["product_id"] == p.id and x["warehouse_id"] == wh.id), None)
    assert on_order_row is not None
    assert on_order_row["on_order"] == 20

    recv = client.post(
        f"/api/purchase-orders/{po['id']}/receive",
        headers=ops,
        json={"lines": [{"line_id": line_id, "quantity": 8}]},
    )
    assert recv.status_code == 200, recv.text
    assert recv.json()["status"] == "partially_received"
    assert recv.json()["lines"][0]["quantity_received"] == 8

    stock = { (r["warehouse_id"], r["product_id"]): r for r in client.get("/api/stock", headers=ops).json() }
    assert stock[(wh.id, p.id)]["on_hand"] == 8
    assert stock[(wh.id, p.id)]["on_order"] == 12

    recv2 = client.post(
        f"/api/purchase-orders/{po['id']}/receive",
        headers=ops,
        json={"lines": [{"line_id": line_id, "quantity": 12}]},
    )
    assert recv2.status_code == 200
    assert recv2.json()["status"] == "received"
    stock = { (r["warehouse_id"], r["product_id"]): r for r in client.get("/api/stock", headers=ops).json() }
    assert stock[(wh.id, p.id)]["on_hand"] == 20
    assert stock[(wh.id, p.id)]["on_order"] == 0


def test_po_cannot_skip_to_received(client, auth_headers, catalog):
    buyer = auth_headers("buyer")
    supplier = _make_supplier(client, buyer)
    p, wh = catalog["p1"], catalog["wh_a"]
    create = client.post(
        "/api/purchase-orders",
        headers=buyer,
        json={
            "supplier_id": supplier["id"],
            "warehouse_id": wh.id,
            "lines": [{"product_id": p.id, "quantity_ordered": 5, "unit_price": "1.00"}],
        },
    )
    po_id = create.json()["id"]
    bad = client.post(
        f"/api/purchase-orders/{po_id}/status",
        headers=buyer,
        json={"status": "received"},
    )
    assert bad.status_code == 409


def test_receive_retry_with_same_key_is_not_double_counted(client, auth_headers, catalog):
    buyer = auth_headers("buyer")
    supplier = _make_supplier(client, buyer)
    p, wh = catalog["p1"], catalog["wh_a"]
    po = client.post(
        "/api/purchase-orders",
        headers=buyer,
        json={
            "supplier_id": supplier["id"],
            "warehouse_id": wh.id,
            "lines": [{"product_id": p.id, "quantity_ordered": 20, "unit_price": "4.50"}],
        },
    ).json()
    for status in ("approved", "sent"):
        client.post(f"/api/purchase-orders/{po['id']}/status", headers=buyer, json={"status": status})
    line_id = po["lines"][0]["id"]

    headers = {**auth_headers("operator"), "Idempotency-Key": "receive-1"}
    body = {"lines": [{"line_id": line_id, "quantity": 8}]}
    first = client.post(f"/api/purchase-orders/{po['id']}/receive", headers=headers, json=body)
    retry = client.post(f"/api/purchase-orders/{po['id']}/receive", headers=headers, json=body)

    assert first.status_code == 200
    assert retry.status_code == 200
    assert retry.json()["lines"][0]["quantity_received"] == 8

    stock = client.get("/api/stock", headers=auth_headers("operator")).json()
    row = next(x for x in stock if x["product_id"] == p.id and x["warehouse_id"] == wh.id)
    assert row["on_hand"] == 8
    assert row["on_order"] == 12
