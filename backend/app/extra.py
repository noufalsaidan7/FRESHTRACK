"""Part 2: product management, inventory, expiry, analytics, recommendations."""
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as m, schemas as s
from .database import get_db
from .security import admin_only, current_user

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

class Adjustment(BaseModel):
    batch_id: int
    change: int = 0
    reason: Literal["adjustment", "expired"]

def find(db: Session, model, key: int):
    row = db.get(model, key)
    if not row:
        raise HTTPException(404, f"{model.__name__} not found")
    return row

def usable(product: m.Product) -> int:
    return sum(b.quantity for b in product.batches if b.expiry_date >= date.today())

def sold_last_30(db: Session) -> dict[int, int]:
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    rows = db.execute(select(m.SaleItem.product_id, func.sum(m.SaleItem.quantity))
                      .join(m.Sale, m.Sale.id == m.SaleItem.sale_id)
                      .where(m.Sale.created_at >= since)
                      .group_by(m.SaleItem.product_id))
    return dict(rows.all())

def batch_info(b: m.Batch) -> dict:
    return {"batch_id": b.id, "product_id": b.product_id, "product": b.product.name,
            "quantity": b.quantity, "expiry_date": b.expiry_date,
            "days_left": (b.expiry_date - date.today()).days}

def stocked_batches(db: Session, until: date):
    return db.scalars(select(m.Batch).where(m.Batch.quantity > 0, m.Batch.expiry_date <= until)
                      .order_by(m.Batch.expiry_date)).all()

def sale_info(x: m.Sale) -> dict:
    return {"id": x.id, "total": float(x.total), "created_at": x.created_at,
            "items": [{"product_id": i.product_id, "batch_id": i.batch_id,
                       "quantity": i.quantity, "unit_price": float(i.unit_price)} for i in x.items]}

@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.scalars(select(m.Category))]

@router.get("/products/{pid}")
def product(pid: int, db: Session = Depends(get_db)):
    p = find(db, m.Product, pid)
    return {**{k: getattr(p, k) for k in s.ProductIn.model_fields}, "id": p.id,
            "price": float(p.price), "available": usable(p)}

@router.put("/products/{pid}", dependencies=[Depends(admin_only)])
def update_product(pid: int, data: s.ProductIn, db: Session = Depends(get_db)):
    p = find(db, m.Product, pid)
    find(db, m.Category, data.category_id)
    clash = db.scalar(select(m.Product.id).where(
        m.Product.id != pid, (m.Product.sku == data.sku) | (m.Product.barcode == data.barcode)))
    if clash:
        raise HTTPException(409, "SKU or barcode already used")
    for key, value in data.model_dump().items():
        setattr(p, key, value)
    db.commit()
    return product(pid, db)

@router.delete("/products/{pid}", status_code=204, dependencies=[Depends(admin_only)])
def delete_product(pid: int, db: Session = Depends(get_db)):
    p = find(db, m.Product, pid)
    if p.batches:
        raise HTTPException(409, "Product has inventory history and cannot be deleted")
    db.delete(p)
    db.commit()

@router.get("/inventory")
def inventory(db: Session = Depends(get_db)):
    return [{"product_id": p.id, "name": p.name, "available": usable(p), "min_stock": p.min_stock}
            for p in db.scalars(select(m.Product))]

@router.get("/inventory/movements")
def movements(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.scalars(select(m.StockMovement).order_by(m.StockMovement.id.desc()).limit(limit))
    return [{"batch_id": r.batch_id, "kind": r.kind, "change": r.change,
             "created_at": r.created_at} for r in rows]

@router.post("/inventory/adjustments", dependencies=[Depends(admin_only)])
def adjust(data: Adjustment, db: Session = Depends(get_db)):
    batch = db.scalar(select(m.Batch).where(m.Batch.id == data.batch_id).with_for_update())
    if not batch:
        raise HTTPException(404, "Batch not found")
    change = data.change
    if data.reason == "expired":
        if batch.expiry_date >= date.today():
            raise HTTPException(409, "Batch has not expired")
        change = -batch.quantity
    if change == 0 or batch.quantity + change < 0:
        raise HTTPException(409, "Invalid quantity change")
    batch.quantity += change
    batch.status = "active" if batch.quantity else "depleted"
    db.add(m.StockMovement(batch_id=batch.id, kind=data.reason, change=change))
    db.commit()
    return {"batch_id": batch.id, "quantity": batch.quantity}

@router.get("/alerts/expiry")
def expiring(days: int = Query(7, ge=0, le=365), db: Session = Depends(get_db)):
    return [{**batch_info(b), "severity": "critical" if (b.expiry_date - date.today()).days <= 3
             else "warning"} for b in stocked_batches(db, date.today() + timedelta(days=days))
            if b.expiry_date >= date.today()]

@router.get("/alerts/expired")
def expired(db: Session = Depends(get_db)):
    return [batch_info(b) for b in stocked_batches(db, date.today() - timedelta(days=1))]

@router.get("/alerts/low-stock")
def low_stock(db: Session = Depends(get_db)):
    return [{**row, "severity": "critical" if row["available"] <= row["min_stock"] / 2 else "warning"}
            for row in inventory(db) if row["available"] < row["min_stock"]]

@router.get("/sales")
def sales(page: int = Query(1, ge=1), db: Session = Depends(get_db)):
    stmt = select(m.Sale).order_by(m.Sale.created_at.desc(), m.Sale.id.desc()).offset((page - 1) * 20).limit(20)
    return [sale_info(x) for x in db.scalars(stmt)]

@router.get("/sales/{sale_id}")
def sale(sale_id: int, db: Session = Depends(get_db)):
    return sale_info(find(db, m.Sale, sale_id))

@router.get("/analytics/dashboard")
def dashboard(db: Session = Depends(get_db)):
    stock = inventory(db)
    return {"total_products": len(stock), "available_units": sum(r["available"] for r in stock),
            "low_stock": len(low_stock(db)), "expiring_7_days": len(expiring(7, db)),
            "expired_batches": len(expired(db)),
            "total_sales": float(db.scalar(select(func.coalesce(func.sum(m.Sale.total), 0))))}

@router.get("/analytics/sales")
def daily_sales(db: Session = Depends(get_db)):
    day = func.date(m.Sale.created_at)
    rows = db.execute(select(day, func.sum(m.Sale.total)).group_by(day).order_by(day))
    return [{"date": str(d), "total": float(t)} for d, t in rows]

@router.get("/analytics/top-products")
def top_products(db: Session = Depends(get_db)):
    top = sorted(sold_last_30(db).items(), key=lambda x: -x[1])[:5]
    return [{"product_id": i, "name": db.get(m.Product, i).name, "sold": q} for i, q in top]

@router.get("/recommendations")
def recommendations(db: Session = Depends(get_db)):
    sold, out = sold_last_30(db), []
    def add(p, kind, message):
        out.append({"product_id": p.id, "product": p.name, "type": kind, "message": message})
    for b in stocked_batches(db, date.today() + timedelta(days=7)):
        days = (b.expiry_date - date.today()).days
        if days >= 0:
            add(b.product, "discount", f"خصم مقترح {50 if days <= 3 else 25}%: "
                f"الدفعة {b.id} فيها {b.quantity} وحدة وباقي على انتهائها {days} يوم")
    for p in db.scalars(select(m.Product)):
        have, sales30 = usable(p), sold.get(p.id, 0)
        if have < p.min_stock:
            add(p, "replenish", f"اطلب {max(p.min_stock * 2, sales30) - have} وحدة: "
                f"المتوفر {have} والحد الأدنى {p.min_stock}")
        elif sales30 > have:
            add(p, "increase", f"ارفع كمية الطلب: بيع {sales30} خلال 30 يوم والمتوفر {have}")
        elif have > p.min_stock * 3 and sales30 < have * 0.1:
            add(p, "review", f"راجع الشراء: المتوفر {have} وبيع {sales30} فقط خلال 30 يوم")
    return out
