import os
from datetime import date, timedelta
os.environ.update(SECRET_KEY="test-only-key-at-least-32-characters-long",
                  DATABASE_URL="sqlite:///./test.db")
import pytest
from fastapi.testclient import TestClient
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import Batch, User
from app.security import hash_password

client = TestClient(app)

@pytest.fixture
def auth():
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add(User(username="admin", role="admin", password_hash=hash_password("pw")))
        db.commit()
    r = client.post("/api/auth/login", data={"username": "admin", "password": "pw"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

def make_stock(auth):
    post = lambda url, body: client.post(url, json=body, headers=auth).json()
    cat = post("/api/categories", {"name": "Dairy"})["id"]
    pid = post("/api/products", {"category_id": cat, "sku": "A", "barcode": "1",
                                 "name": "Milk", "price": "6.00"})["id"]
    ids = [post("/api/batches", {"product_id": pid, "quantity": q,
                "expiry_date": str(date.today() + timedelta(days=d))})["id"]
           for q, d in ((10, 30), (5, 3), (7, -1))]
    return pid, ids

def test_protected(auth):
    assert client.get("/api/products").status_code == 401

def test_fefo_skips_expired(auth):
    pid, (late, soon, expired) = make_stock(auth)
    r = client.post("/api/sales", json={"items": [{"product_id": pid, "quantity": 8}]}, headers=auth)
    assert r.status_code == 201 and r.json()["total"] == 48
    assert r.json()["items"] == [{"batch_id": soon, "quantity": 5}, {"batch_id": late, "quantity": 3}]

def test_oversell_rolls_back(auth):
    pid, ids = make_stock(auth)
    line = {"product_id": pid, "quantity": 10}
    r = client.post("/api/sales", json={"items": [line, line]}, headers=auth)
    assert r.status_code == 409
    with SessionLocal() as db:
        assert [db.get(Batch, i).quantity for i in ids] == [10, 5, 7]
