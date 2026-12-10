"""
/api/meta — Mis Datos: tables, row counts, last record date.
Schema: torvalia
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/meta", tags=["meta"])

TABLES = [
    "customers", "employees", "products", "suppliers", "warehouses",
    "sales_orders", "sales_order_lines", "invoices", "payments",
    "purchase_orders", "purchase_order_lines", "product_cost_history",
    "discount_approvals", "inventory", "shipments",
    "stockout_events", "support_tickets", "credit_limit_changes",
]


@router.get("/tables")
async def get_tables(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "message": "DATABASE_URL no configurado", "tables": []}

    result = []
    for t in TABLES:
        try:
            r = await db.execute(text(f'SELECT COUNT(*) FROM {DB_SCHEMA}."{t}"'))
            count = r.scalar()

            # Try to find a date column for last_record
            date_col = None
            for col in ["order_date", "invoice_date", "effective_date", "requested_at",
                        "ship_date", "payment_date", "changed_at", "hire_date",
                        "last_counted_at", "start_date", "opened_at"]:
                try:
                    dr = await db.execute(text(
                        f'SELECT MAX("{col}") FROM {DB_SCHEMA}."{t}"'
                    ))
                    val = dr.scalar()
                    if val:
                        date_col = str(val)[:10]
                        break
                except Exception:
                    continue

            if date_col is None:
                try:
                    dr = await db.execute(text(
                        f'SELECT MAX(created_at) FROM {DB_SCHEMA}."{t}"'
                    ))
                    val = dr.scalar()
                    if val:
                        date_col = str(val)[:10]
                except Exception:
                    pass

            result.append({"table": t, "rows": count, "last_date": date_col})
        except Exception as e:
            result.append({"table": t, "rows": None, "last_date": None, "error": str(e)})

    return {"schema": DB_SCHEMA, "tables": result}
