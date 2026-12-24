def test_transfer_out_in_transit_then_confirm(client, auth_headers, catalog):
    p = catalog["p1"]
    src, dst = catalog["wh_a"], catalog["wh_b"]

    client.post(
        "/api/movements",
        headers=auth_headers("operator"),
        json={"product_id": p.id, "warehouse_id": src.id, "movement_type": "receipt", "quantity": 40},
    )

    start = client.post(
        "/api/transfers",
        headers=auth_headers("operator"),
        json={
            "from_warehouse_id": src.id,
            "to_warehouse_id": dst.id,
            "lines": [{"product_id": p.id, "quantity": 15}],
            "notes": "move east->west",
        },
    )
    assert start.status_code == 201, start.text
    transfer = start.json()
    assert transfer["status"] == "in_transit"

    stock = { (r["warehouse_id"], r["product_id"]): r for r in client.get("/api/stock", headers=auth_headers("admin")).json() }
    assert stock[(src.id, p.id)]["on_hand"] == 25
    # destination shouldn't have stock yet
    assert (dst.id, p.id) not in stock or stock[(dst.id, p.id)]["on_hand"] == 0

    confirm = client.post(f"/api/transfers/{transfer['id']}/confirm", headers=auth_headers("operator"))
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "completed"

    stock = { (r["warehouse_id"], r["product_id"]): r for r in client.get("/api/stock", headers=auth_headers("admin")).json() }
    assert stock[(src.id, p.id)]["on_hand"] == 25
    assert stock[(dst.id, p.id)]["on_hand"] == 15


def test_transfer_insufficient_stock(client, auth_headers, catalog):
    p = catalog["p1"]
    src, dst = catalog["wh_a"], catalog["wh_b"]
    client.post(
        "/api/movements",
        headers=auth_headers("operator"),
        json={"product_id": p.id, "warehouse_id": src.id, "movement_type": "receipt", "quantity": 3},
    )
    r = client.post(
        "/api/transfers",
        headers=auth_headers("operator"),
        json={
            "from_warehouse_id": src.id,
            "to_warehouse_id": dst.id,
            "lines": [{"product_id": p.id, "quantity": 10}],
        },
    )
    assert r.status_code == 409
