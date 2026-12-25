from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import extra, models as m, schemas as s, services
from .database import Base, engine, get_db
from .security import admin_only, create_token, current_user, verify_password

Base.metadata.create_all(engine)  # Alembic replaces this in a later part
app = FastAPI(title="FRESHTRACK API", version="0.1.0")
api = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

def save(db: Session, row):
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Duplicate or invalid reference")
    return row

@app.post("/api/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(m.User).where(m.User.username == form.username))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Wrong username or password")
    return {"access_token": create_token(user.username), "token_type": "bearer"}

@api.post("/categories", status_code=201, dependencies=[Depends(admin_only)])
def add_category(data: s.CategoryIn, db: Session = Depends(get_db)):
    row = save(db, m.Category(name=data.name))
    return {"id": row.id, "name": row.name}

@api.post("/products", status_code=201, dependencies=[Depends(admin_only)])
def add_product(data: s.ProductIn, db: Session = Depends(get_db)):
    if not db.get(m.Category, data.category_id):
        raise HTTPException(404, "Category not found")
    return {"id": save(db, m.Product(**data.model_dump())).id}

@api.get("/products")
def list_products(q: str = "", page: int = 1, db: Session = Depends(get_db)):
    stmt = select(m.Product).where(m.Product.name.contains(q)).order_by(m.Product.id)
    rows = db.scalars(stmt.offset((max(page, 1) - 1) * 20).limit(20))
    return [{"id": p.id, "sku": p.sku, "name": p.name, "price": float(p.price)} for p in rows]

@api.post("/batches", status_code=201)
def add_batch(data: s.BatchIn, db: Session = Depends(get_db)):
    return {"id": services.add_batch(db, data).id}

@api.post("/sales", status_code=201, responses={409: {"description": "Insufficient stock"}})
def add_sale(data: s.SaleIn, db: Session = Depends(get_db)):
    sale = services.create_sale(db, data)
    return {"id": sale.id, "total": float(sale.total),
            "items": [{"batch_id": i.batch_id, "quantity": i.quantity} for i in sale.items]}

app.include_router(api)
app.include_router(extra.router)

# Serve the Arabic dashboard (must stay after the API routes)
from pathlib import Path
from fastapi.staticfiles import StaticFiles

app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "frontend", html=True))
