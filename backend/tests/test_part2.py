from tests.test_core import auth, client, make_stock  # noqa: F401 (auth is a fixture)

def test_alerts_and_writeoff(auth):
    pid, (_, soon, old) = make_stock(auth)
    assert [a["batch_id"] for a in client.get("/api/alerts/expiry", headers=auth).json()] == [soon]
    assert client.get("/api/alerts/expired", headers=auth).json()[0]["batch_id"] == old
    body = {"batch_id": old, "reason": "expired"}
    r = client.post("/api/inventory/adjustments", json=body, headers=auth)
    assert r.json()["quantity"] == 0
    assert client.get("/api/alerts/expired", headers=auth).json() == []

def test_no_negative_stock(auth):
    _, (late, _, _) = make_stock(auth)
    body = {"batch_id": late, "change": -11, "reason": "adjustment"}
    assert client.post("/api/inventory/adjustments", json=body, headers=auth).status_code == 409

def test_dashboard_and_recommendations(auth):
    pid, _ = make_stock(auth)
    client.post("/api/sales", json={"items": [{"product_id": pid, "quantity": 2}]}, headers=auth)
    data = client.get("/api/analytics/dashboard", headers=auth).json()
    assert data["available_units"] == 13 and data["total_sales"] == 12
    kinds = [r["type"] for r in client.get("/api/recommendations", headers=auth).json()]
    assert "discount" in kinds

def test_safe_delete(auth):
    pid, _ = make_stock(auth)
    assert client.delete(f"/api/products/{pid}", headers=auth).status_code == 409
