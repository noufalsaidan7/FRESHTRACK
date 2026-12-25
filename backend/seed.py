"""Fictional demo data only. Safe to run repeatedly (keyed by SKU)."""
import os
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select
from app.database import Base, SessionLocal, engine
from app.models import Category, Product, User
from app.schemas import BatchIn, SaleIn, SaleLine
from app.security import hash_password
from app.services import add_batch, create_sale

# sku, category, name, price (SAR), min_stock, [(quantity, days to expiry)], units to sell
PRODUCTS = [
    ("MILK", "الألبان والأجبان", "حليب طازج ١ لتر (تجريبي)", 6, 10, [(5, 2), (20, 20)], 0),
    ("LABAN", "الألبان والأجبان", "لبن طازج ٢ لتر", 11, 12, [(18, 3), (30, 14)], 14),
    ("CHEESE", "الألبان والأجبان", "جبنة بيضاء ٥٠٠ جم", 17.5, 8, [(4, -2), (25, 60)], 6),
    ("TOMATO", "الخضروات والفواكه", "طماطم محلية ١ كجم", 7.5, 20, [(35, 4)], 22),
    ("BANANA", "الخضروات والفواكه", "موز ١ كجم", 6.75, 15, [(9, 2)], 3),
    ("BREAD", "المخبوزات", "خبز بر", 4, 25, [(10, -1), (30, 3)], 18),
    ("SAMOLI", "المخبوزات", "صامولي ٦ حبات", 3.5, 20, [(16, 2)], 9),
    ("WATER", "المشروبات", "مياه ٣٣٠ مل × ٤٠", 14, 30, [(120, 300)], 45),
    ("JUICE", "المشروبات", "عصير برتقال ١٫٤ لتر", 12, 10, [(14, 6), (24, 45)], 11),
    ("RICE", "المواد الغذائية", "أرز بسمتي ٥ كجم", 48, 10, [(90, 365)], 4),
    ("DATES", "المواد الغذائية", "تمر سكري ١ كجم", 32, 12, [(7, 120)], 2),
    ("CHICKEN", "المنتجات المجمدة", "دجاج مجمد ١ كجم", 18, 15, [(40, 25)], 12),
    ("VEG", "المنتجات المجمدة", "خضار مشكلة مجمدة ٤٥٠ جم", 8, 10, [(6, 90)], 1),
    ("SOAP", "المنظفات", "سائل غسيل الصحون ١ لتر", 9.5, 10, [(55, 500)], 0),
]

def seed(db):
    if not db.scalar(select(User).where(User.username == "admin")):
        db.add(User(username="admin", role="admin",
                    password_hash=hash_password(os.environ["ADMIN_PASSWORD"])))
        db.commit()
    today = date.today()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for n, (sku, cat_name, name, price, minimum, batches, sold) in enumerate(PRODUCTS, 1):
        if db.scalar(select(Product).where(Product.sku == f"DEMO-{sku}")):
            continue
        cat = db.scalar(select(Category).where(Category.name == cat_name))
        if not cat:
            cat = Category(name=cat_name)
            db.add(cat)
            db.flush()
        product = Product(category_id=cat.id, sku=f"DEMO-{sku}", barcode=f"99{n:08d}",
                          name=name, price=price, min_stock=minimum)
        db.add(product)
        db.commit()
        for qty, days in batches:
            add_batch(db, BatchIn(product_id=product.id, quantity=qty,
                                  expiry_date=today + timedelta(days=days)))
        if sold:  # split into two sales on different days for the sales chart
            for part, ago in ((sold // 2, n % 7 + 1), (sold - sold // 2, n % 3)):
                if part:
                    sale = create_sale(db, SaleIn(items=[SaleLine(product_id=product.id, quantity=part)]))
                    sale.created_at = now - timedelta(days=ago)
                    db.commit()

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    print("Seed done")
