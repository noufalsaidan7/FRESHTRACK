from datetime import date
from decimal import Decimal
from pydantic import BaseModel, Field

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class ProductIn(BaseModel):
    category_id: int
    sku: str = Field(min_length=1, max_length=40)
    barcode: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=150)
    description: str = Field("", max_length=500)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    min_stock: int = Field(0, ge=0)

class BatchIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    expiry_date: date

class SaleLine(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)

class SaleIn(BaseModel):
    items: list[SaleLine] = Field(min_length=1)
