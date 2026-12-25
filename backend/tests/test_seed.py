import os
from sqlalchemy import func, select
from tests.test_core import auth, client  # noqa: F401
from app.database import SessionLocal
from app.models import Product, Sale
from seed import PRODUCTS, seed

def test_seed_is_repeatable(auth):
    os.environ.setdefault("ADMIN_PASSWORD", "pw")
    count = lambda db, model: db.scalar(select(func.count()).select_from(model))
    with SessionLocal() as db:
        seed(db)
        first = count(db, Sale)
        seed(db)
        assert count(db, Product) == len(PRODUCTS)
        assert count(db, Sale) == first
    assert client.get("/api/alerts/expired", headers=auth).json()
    assert client.get("/api/alerts/low-stock", headers=auth).json()
