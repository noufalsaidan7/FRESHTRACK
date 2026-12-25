# FRESHTRACK | فريش تراك

**Smarter Inventory. Less Waste. Better Decisions.**

An Arabic-first inventory and expiry management MVP for supermarkets, built with FastAPI.
All data shown is fictional demo data.

> **ملخص:** منصة لإدارة مخزون السوبر ماركت ومتابعة صلاحية الدفعات وتسجيل المبيعات،
> مع تحليلات وتوصيات مبنية على قواعد واضحة للمساعدة في تقليل الهدر.

## Screenshots
![Dashboard](screenshots/dashboard.png)
![Charts](screenshots/charts.png)
![Alerts](screenshots/alerts.png)
![API recommendations](screenshots/api-recommendations.png)
![FEFO sale](screenshots/api-fefo-sale.png)
![Insufficient stock](screenshots/api-stock-rejected.png)
![API dashboard](screenshots/api-dashboard.png)

## Features
- Batch-level expiry tracking: one product, many batches
- FEFO sales (First Expired, First Out) that skip expired stock
- Transactional sales: insufficient stock rolls back the whole sale
- Stock movements, adjustments and expired write-off
- Expiry and low-stock alerts, sales analytics
- Rule-based recommendations with a stated reason (no AI/ML)
- JWT login, scrypt password hashing, admin/staff roles
- Arabic RTL dashboard connected to the real API

## Stack
Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic, SQLite (PostgreSQL configurable),
HTML/CSS/JavaScript, Chart.js, Pytest.

## Architecture
Browser → FastAPI routes → services (sales and batch rules) → SQLAlchemy → database

```mermaid
erDiagram
  categories ||--o{ products : groups
  products ||--o{ inventory_batches : has
  sales ||--|{ sale_items : contains
  products ||--o{ sale_items : sold
  inventory_batches ||--o{ sale_items : supplies
  inventory_batches ||--o{ stock_movements : records
  products ||--o{ alerts : raises
  users {
    string username
    string role
  }
```

## Run locally (Windows PowerShell)
```powershell
git clone https://github.com/noufalsaidan7/FRESHTRACK.git
cd FRESHTRACK
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Copy-Item .env.example .env   # then set SECRET_KEY and ADMIN_PASSWORD
cd backend
python seed.py
uvicorn app.main:app --reload
```
- Dashboard: http://127.0.0.1:8000
- API docs (Swagger): http://127.0.0.1:8000/docs
- Demo login: `admin` with the `ADMIN_PASSWORD` you set in `.env`

## Tests
```powershell
cd backend
python -m pytest -q
```

## Known limitations
- Tested with SQLite only; PostgreSQL has not been verified
- No database migrations (Alembic) yet
- Alerts are computed on request; the `alerts` table and read/unread status are not used yet
- No settings page; product create/edit is available through the API only
- Not deployed; intended for local demonstration

## Author
Nouf Alsaidan, Software Engineering graduate

