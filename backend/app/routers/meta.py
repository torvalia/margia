"""
/api/meta — Mis Datos: tables, row counts, last record date, freshness.
Schema: torvalia
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from datetime import date

router = APIRouter(prefix="/api/meta", tags=["meta"])

TABLES = [
    "customers", "employees", "products", "suppliers", "warehouses",
    "sales_orders", "sales_order_lines", "invoices", "payments",
    "purchase_orders", "purchase_order_lines", "product_cost_history",
    "discount_approvals", "inventory", "shipments",
    "stockout_events", "support_tickets", "credit_limit_changes",
]

DATE_COLS = {
    "sales_orders": "order_date",
    "sales_order_lines": "created_at",
    "invoices": "invoice_date",
    "payments": "payment_date",
    "purchase_orders": "order_date",
    "purchase_order_lines": "created_at",
    "product_cost_history": "effective_date",
    "discount_approvals": "requested_at",
    "inventory": "last_counted_at",
    "shipments": "ship_date",
    "stockout_events": "start_date",
    "support_tickets": "opened_at",
    "credit_limit_changes": "changed_at",
    "employees": "hire_date",
    "customers": "created_at",
    "products": "created_at",
    "suppliers": "created_at",
    "warehouses": "created_at",
}


@router.get("/tables")
async def get_tables(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "message": "DATABASE_URL no configurado", "tables": []}

    result = []
    for t in TABLES:
        try:
            r = await db.execute(text(f'SELECT COUNT(*) FROM {DB_SCHEMA}."{t}"'))
            count = r.scalar()
            date_col = DATE_COLS.get(t)
            last_date = None
            if date_col:
                try:
                    dr = await db.execute(text(
                        f'SELECT MAX("{date_col}") FROM {DB_SCHEMA}."{t}"'
                    ))
                    val = dr.scalar()
                    if val:
                        last_date = str(val)[:10]
                except Exception:
                    pass
            result.append({"table": t, "rows": count, "last_date": last_date})
        except Exception as e:
            result.append({"table": t, "rows": None, "last_date": None, "error": str(e)})

    return {"schema": DB_SCHEMA, "tables": result}


@router.get("/freshness")
async def get_freshness(db: AsyncSession = Depends(get_db)):
    """Returns last_data_date and today for the Home page header."""
    if db is None:
        return {"error": "sin_dato", "last_data_date": None, "today": str(date.today())}
    try:
        r = await db.execute(text(f"SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders"))
        last_date = r.scalar()
        return {
            "last_data_date": str(last_date)[:10] if last_date else None,
            "today": str(date.today()),
            "source": f"{DB_SCHEMA}.sales_orders.order_date",
        }
    except Exception as e:
        return {"error": str(e), "last_data_date": None, "today": str(date.today())}
