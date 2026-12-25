def test_repeated_bad_logins_are_throttled(client, users):
    body = {"email": "nobody@test.local", "password": "wrong"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=body).status_code == 401
    blocked = client.post("/api/auth/login", json=body)
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_successful_login_still_works(client, users):
    r = client.post("/api/auth/login", json={"email": "admin@test.local", "password": "password123"})
    assert r.status_code == 200
    assert r.json()["role"] == "admin"
