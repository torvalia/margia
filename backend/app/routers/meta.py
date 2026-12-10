"""
/api/meta — schema introspection and data freshness.
Returns tables, row counts, and latest date per table.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
import os
from datetime import date

router = APIRouter(prefix="/api/meta", tags=["meta"])

DB_SCHEMA = "torvalia"


@router.get("/tables")
async def list_tables(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "message": "DATABASE_URL no configurado"}
    try:
        result = await db.execute(text(f"""
            SELECT
                t.table_name,
                COALESCE(s.n_live_tup, 0) AS row_count
            FROM information_schema.tables t
            LEFT JOIN pg_stat_user_tables s ON s.relname = t.table_name AND s.schemaname = '{DB_SCHEMA}'
            WHERE t.table_schema = '{DB_SCHEMA}'
              AND t.table_type = 'BASE TABLE'
            ORDER BY t.table_name
        """))
        rows = result.fetchall()

        # For each table, find date columns and get latest date
        tables = []
        for row in rows:
            tname, rcount = row
            # Find date columns
            dc_result = await db.execute(text(f"""
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = '{DB_SCHEMA}' AND table_name = :t
                  AND data_type IN ('date','timestamp with time zone','timestamp without time zone')
                LIMIT 1
            """), {"t": tname})
            dcol_row = dc_result.fetchone()
            dcol = dcol_row[0] if dcol_row else None

            last_date = None
            if dcol:
                try:
                    dr = await db.execute(text(f'SELECT MAX("{dcol}") FROM {DB_SCHEMA}."{tname}"'))
                    val = dr.scalar()
                    last_date = str(val)[:10] if val else None
                except Exception:
                    pass

            # Get all columns for this table
            col_result = await db.execute(text(f"""
                SELECT column_name, data_type FROM information_schema.columns
                WHERE table_schema = '{DB_SCHEMA}' AND table_name = :t
                ORDER BY ordinal_position
            """), {"t": tname})
            cols = [{"name": r[0], "type": r[1]} for r in col_result.fetchall()]

            tables.append({
                "table": tname,
                "schema": DB_SCHEMA,
                "row_count": int(rcount or 0),
                "date_column": dcol,
                "last_date": last_date,
                "columns": cols,
            })
        return {"tables": tables, "db_available": True, "schema": DB_SCHEMA}
    except Exception as e:
        return {"error": str(e), "db_available": False}


@router.get("/freshness")
async def freshness(db: AsyncSession = Depends(get_db)):
    """Return the latest date found across all date columns in all tables."""
    if db is None:
        return {"last_data_date": None, "today": str(date.today()), "db_available": False}
    try:
        # Get all tables in torvalia schema
        result = await db.execute(text(f"""
            SELECT t.table_name, c.column_name
            FROM information_schema.tables t
            JOIN information_schema.columns c ON c.table_name = t.table_name AND c.table_schema = t.table_schema
            WHERE t.table_schema = '{DB_SCHEMA}'
              AND t.table_type = 'BASE TABLE'
              AND c.data_type IN ('date','timestamp with time zone','timestamp without time zone')
        """))
        pairs = result.fetchall()

        latest = None
        for tname, dcol in pairs:
            try:
                dr = await db.execute(text(f'SELECT MAX("{dcol}") FROM {DB_SCHEMA}."{tname}"'))
                val = dr.scalar()
                if val:
                    val_str = str(val)[:10]
                    if latest is None or val_str > latest:
                        latest = val_str
            except Exception:
                continue

        return {
            "last_data_date": latest,
            "today": str(date.today()),
            "db_available": True,
            "schema": DB_SCHEMA,
        }
    except Exception as e:
        return {"error": str(e), "last_data_date": None, "today": str(date.today()), "db_available": False}
