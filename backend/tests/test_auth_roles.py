def test_login_and_me(client, users):
    r = client.post("/api/auth/login", json={"email": "admin@test.local", "password": "password123"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_viewer_cannot_post_movement(client, auth_headers, catalog):
    p, wh = catalog["p1"], catalog["wh_a"]
    r = client.post(
        "/api/movements",
        headers=auth_headers("viewer"),
        json={"product_id": p.id, "warehouse_id": wh.id, "movement_type": "receipt", "quantity": 1},
    )
    assert r.status_code == 403


def test_operator_cannot_create_po(client, auth_headers, catalog):
    # need a supplier first — create as buyer
    supplier = client.post(
        "/api/suppliers",
        headers=auth_headers("buyer"),
        json={"code": "S2", "name": "Other"},
    ).json()
    r = client.post(
        "/api/purchase-orders",
        headers=auth_headers("operator"),
        json={
            "supplier_id": supplier["id"],
            "warehouse_id": catalog["wh_a"].id,
            "lines": [{"product_id": catalog["p1"].id, "quantity_ordered": 1, "unit_price": "1"}],
        },
    )
    assert r.status_code == 403


def test_buyer_cannot_receive_po(client, auth_headers, catalog):
    buyer = auth_headers("buyer")
    supplier = client.post(
        "/api/suppliers",
        headers=buyer,
        json={"code": "S3", "name": "Recv Block"},
    ).json()
    po = client.post(
        "/api/purchase-orders",
        headers=buyer,
        json={
            "supplier_id": supplier["id"],
            "warehouse_id": catalog["wh_a"].id,
            "lines": [{"product_id": catalog["p1"].id, "quantity_ordered": 5, "unit_price": "2"}],
        },
    ).json()
    for st in ("approved", "sent"):
        client.post(f"/api/purchase-orders/{po['id']}/status", headers=buyer, json={"status": st})
    r = client.post(
        f"/api/purchase-orders/{po['id']}/receive",
        headers=buyer,
        json={"lines": [{"line_id": po["lines"][0]["id"], "quantity": 1}]},
    )
    assert r.status_code == 403
