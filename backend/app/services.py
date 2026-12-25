from datetime import date
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Batch, Product, Sale, SaleItem, StockMovement
from .schemas import BatchIn, SaleIn

def add_batch(db: Session, data: BatchIn) -> Batch:
    if not db.get(Product, data.product_id):
        raise HTTPException(404, "Product not found")
    batch = Batch(**data.model_dump())
    db.add(batch)
    db.flush()
    db.add(StockMovement(batch_id=batch.id, kind="addition", change=batch.quantity))
    db.commit()
    return batch

def create_sale(db: Session, data: SaleIn) -> Sale:
    """FEFO sale: everything is saved, or nothing."""
    try:
        sale = Sale(total=0)
        db.add(sale)
        for line in sorted(data.items, key=lambda i: i.product_id):
            product = db.get(Product, line.product_id)
            if not product:
                raise HTTPException(404, "Product not found")
            batches = db.scalars(
                select(Batch)
                .where(Batch.product_id == product.id, Batch.quantity > 0,
                       Batch.expiry_date >= date.today())
                .order_by(Batch.expiry_date, Batch.id)
                .with_for_update()  # row locks on PostgreSQL
            ).all()
            if sum(b.quantity for b in batches) < line.quantity:
                raise HTTPException(409, f"Insufficient stock for {product.sku}")
            left = line.quantity
            for batch in batches:
                take = min(left, batch.quantity)
                batch.quantity -= take
                if batch.quantity == 0:
                    batch.status = "depleted"
                sale.items.append(SaleItem(product_id=product.id, batch_id=batch.id,
                                           quantity=take, unit_price=product.price))
                db.add(StockMovement(batch_id=batch.id, kind="sale", change=-take))
                sale.total += product.price * take
                left -= take
                if left == 0:
                    break
        db.commit()
        return sale
    except Exception:
        db.rollback()
        raise
