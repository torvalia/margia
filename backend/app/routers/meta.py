"""
/api/meta — schema introspection and data freshness.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from datetime import date

router = APIRouter(prefix="/api/meta", tags=["meta"])

DB_SCHEMA = "torvalia"

DATE_COLS = {
    "sales_orders": "order_date",
    "invoices": "invoice_date",
    "payments": "payment_date",
    "product_cost_history": "effective_date",
    "discount_approvals": "requested_at",
    "purchase_orders": "order_date",
    "support_tickets": "opened_at",
    "credit_limit_changes": "changed_at",
    "shipments": "ship_date",
    "stockout_events": "start_date",
}


@router.get("/tables")
async def get_tables(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_base", "tables": [], "db_available": False}

    try:
        r = await db.execute(text(f"""
            SELECT t.table_name,
                   (SELECT COUNT(*) FROM information_schema.columns c
                    WHERE c.table_schema = '{DB_SCHEMA}' AND c.table_name = t.table_name) as col_count
            FROM information_schema.tables t
            WHERE t.table_schema = '{DB_SCHEMA}' AND t.table_type = 'BASE TABLE'
            ORDER BY t.table_name
        """))
        table_rows = r.fetchall()

        tables = []
        for trow in table_rows:
            tname = trow[0]
            col_count = int(trow[1])

            # Row count
            try:
                cr = await db.execute(text(f'SELECT COUNT(*) FROM {DB_SCHEMA}."{tname}"'))
                row_count = cr.scalar() or 0
            except:
                row_count = None

            # Last date
            last_date = None
            dcol = DATE_COLS.get(tname)
            if dcol:
                try:
                    dr = await db.execute(text(f'SELECT MAX("{dcol}") FROM {DB_SCHEMA}."{tname}"'))
                    last_date = str(dr.scalar()) if dr.scalar() else None
                except:
                    pass

            # Columns
            try:
                colr = await db.execute(text(f"""
                    SELECT column_name, data_type FROM information_schema.columns
                    WHERE table_schema = '{DB_SCHEMA}' AND table_name = :t
                    ORDER BY ordinal_position
                """), {"t": tname})
                columns = [{"name": c[0], "type": c[1]} for c in colr.fetchall()]
            except:
                columns = []

            tables.append({
                "table_name": tname,
                "schema": DB_SCHEMA,
                "row_count": row_count,
                "col_count": col_count,
                "last_date": last_date,
                "date_column": dcol,
                "columns": columns,
            })

        overall_last = max(
            (t["last_date"] for t in tables if t["last_date"]),
            default=None
        )

        return {
            "schema": DB_SCHEMA,
            "today": str(date.today()),
            "last_data_date": overall_last,
            "total_tables": len(tables),
            "db_available": True,
            "tables": tables,
        }
    except Exception as e:
        return {"error": str(e), "db_available": False, "tables": []}


@router.get("/freshness")
async def get_freshness(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_base", "db_available": False}

    try:
        dates = {}
        for tname, dcol in DATE_COLS.items():
            try:
                r = await db.execute(text(f'SELECT MAX("{dcol}") FROM {DB_SCHEMA}."{tname}"'))
                val = r.scalar()
                if val:
                    dates[tname] = str(val)
            except:
                pass

        overall = max(dates.values()) if dates else None
        return {
            "today": str(date.today()),
            "last_data_date": overall,
            "per_table": dates,
            "db_available": True,
        }
    except Exception as e:
        return {"error": str(e), "db_available": False}
