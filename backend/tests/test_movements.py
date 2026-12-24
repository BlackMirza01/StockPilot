def test_receipt_updates_balance(client, auth_headers, catalog):
    p, wh = catalog["p1"], catalog["wh_a"]
    r = client.post(
        "/api/movements",
        headers={**auth_headers("operator"), "Idempotency-Key": "recv-1"},
        json={
            "product_id": p.id,
            "warehouse_id": wh.id,
            "movement_type": "receipt",
            "quantity": 50,
            "reference": "RCV-1",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["balance_after"] == 50
    assert body["quantity"] == 50

    stock = client.get("/api/stock", headers=auth_headers("viewer"))
    assert stock.status_code == 200
    row = next(x for x in stock.json() if x["product_id"] == p.id and x["warehouse_id"] == wh.id)
    assert row["on_hand"] == 50
    assert row["available"] == 50


def test_issue_rejects_negative_with_409(client, auth_headers, catalog):
    p, wh = catalog["p1"], catalog["wh_a"]
    client.post(
        "/api/movements",
        headers=auth_headers("operator"),
        json={"product_id": p.id, "warehouse_id": wh.id, "movement_type": "receipt", "quantity": 10},
    )
    r = client.post(
        "/api/movements",
        headers=auth_headers("operator"),
        json={"product_id": p.id, "warehouse_id": wh.id, "movement_type": "issue", "quantity": 25},
    )
    assert r.status_code == 409
    stock = client.get("/api/stock", headers=auth_headers("admin"))
    row = next(x for x in stock.json() if x["product_id"] == p.id and x["warehouse_id"] == wh.id)
    assert row["on_hand"] == 10  # unchanged after reject


def test_idempotency_key_replays(client, auth_headers, catalog):
    p, wh = catalog["p1"], catalog["wh_a"]
    payload = {
        "product_id": p.id,
        "warehouse_id": wh.id,
        "movement_type": "receipt",
        "quantity": 7,
    }
    headers = {**auth_headers("operator"), "Idempotency-Key": "same-key"}
    first = client.post("/api/movements", headers=headers, json=payload)
    second = client.post("/api/movements", headers=headers, json=payload)
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    stock = client.get("/api/stock", headers=auth_headers("admin"))
    row = next(x for x in stock.json() if x["product_id"] == p.id and x["warehouse_id"] == wh.id)
    assert row["on_hand"] == 7


def test_adjustment_down_atomic(client, auth_headers, catalog):
    p, wh = catalog["p2"], catalog["wh_a"]
    client.post(
        "/api/movements",
        headers=auth_headers("admin"),
        json={"product_id": p.id, "warehouse_id": wh.id, "movement_type": "receipt", "quantity": 5},
    )
    bad = client.post(
        "/api/movements",
        headers=auth_headers("admin"),
        json={"product_id": p.id, "warehouse_id": wh.id, "movement_type": "adjustment", "quantity": -9},
    )
    assert bad.status_code == 409
    ok = client.post(
        "/api/movements",
        headers=auth_headers("admin"),
        json={"product_id": p.id, "warehouse_id": wh.id, "movement_type": "adjustment", "quantity": -2},
    )
    assert ok.status_code == 201
    assert ok.json()["balance_after"] == 3
