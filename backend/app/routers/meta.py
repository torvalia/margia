"""
/api/meta — schema introspection and data freshness.
Returns tables, row counts, and latest date per table.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
import os

router = APIRouter(prefix="/api/meta", tags=["meta"])

DB_AVAILABLE = bool(os.environ.get("DATABASE_URL", ""))


@router.get("/tables")
async def list_tables(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "message": "DATABASE_URL no configurado"}
    try:
        result = await db.execute(text("""
            SELECT
                t.table_name,
                pg_stat_user_tables.n_live_tup AS row_count,
                (SELECT MAX(col.column_name::text)
                 FROM information_schema.columns col
                 WHERE col.table_name = t.table_name
                   AND col.table_schema = 'public'
                   AND col.data_type IN ('date','timestamp with time zone','timestamp without time zone')
                 LIMIT 1) AS date_column
            FROM information_schema.tables t
            LEFT JOIN pg_stat_user_tables
                ON pg_stat_user_tables.relname = t.table_name
            WHERE t.table_schema = 'public'
              AND t.table_type = 'BASE TABLE'
            ORDER BY t.table_name
        """))
        rows = result.fetchall()
        tables = []
        for row in rows:
            tname, rcount, dcol = row
            last_date = None
            if dcol:
                try:
                    dr = await db.execute(text(f'SELECT MAX("{dcol}") FROM "{tname}"'))
                    last_date = str(dr.scalar()) if dr.scalar() else None
                except Exception:
                    pass
            tables.append({
                "table": tname,
                "row_count": rcount,
                "date_column": dcol,
                "last_date": last_date,
            })
        return {"tables": tables, "db_available": True}
    except Exception as e:
        return {"error": str(e), "db_available": False}


@router.get("/freshness")
async def freshness(db: AsyncSession = Depends(get_db)):
    """Return the latest date found across all date columns in all tables."""
    if db is None:
        return {"last_data_date": None, "db_available": False}
    try:
        result = await db.execute(text("""
            SELECT MAX(latest) FROM (
                SELECT MAX(c.column_name) as latest
                FROM information_schema.columns c
                WHERE c.table_schema='public'
                  AND c.data_type IN ('date','timestamp with time zone','timestamp without time zone')
            ) sub
        """))
        return {"last_data_date": str(result.scalar()), "db_available": True}
    except Exception as e:
        return {"error": str(e), "db_available": False}
