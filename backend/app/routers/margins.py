"""
/api/margins — margin analysis by entity (vendor, customer, category, branch, product, supplier).
All calculations: weighted margin = SUM(margin_amount) / SUM(revenue) — not simple average.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from typing import Optional

router = APIRouter(prefix="/api/margins", tags=["margins"])

DB_SCHEMA = "torvalia"


async def _discover_sales(db):
    """Return (table_name, col_map) or (None, {})."""
    candidates = ["ventas","pedidos","ordenes","sales","orders","lineas_pedido","detalle_pedido","order_lines","sale_lines","sales_order_lines"]
    r = await db.execute(text(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='{DB_SCHEMA}' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    if not row:
        return None, {}
    tname = row[0]
    r2 = await db.execute(text(f"SELECT column_name FROM information_schema.columns WHERE table_schema='{DB_SCHEMA}' AND table_name=:t"), {"t": tname})
    cols = [c[0] for c in r2.fetchall()]

    def find(keywords):
        for c in cols:
            if any(k in c.lower() for k in keywords):
                return c
        return None

    return tname, {
        "price": find(["unit_price","precio_venta","precio","price","total","importe","revenue"]),
        "cost": find(["unit_cost","costo","cost"]),
        "margin": find(["margen","margin"]),
        "date": find(["fecha","date","order_date","created_at"]),
        "vendor": find(["vendedor","vendor","seller","sales_rep","rep_name"]),
        "customer": find(["cliente","customer","client","customer_name"]),
        "category": find(["categoria","category","cat","familia","family","product_category"]),
        "branch": find(["sucursal","branch","tienda","store","ubicacion","location"]),
        "product": find(["producto","product","sku","articulo","product_name","item"]),
        "supplier": find(["proveedor","supplier","fabricante","vendor_name","supplier_name"]),
        "quantity": find(["cantidad","qty","quantity","unidades"]),
        "currency": find(["moneda","currency"]),
        "discount": find(["descuento","discount","discount_pct"]),
    }


def _margin_expr(col_map):
    p = col_map.get("price")
    c = col_map.get("cost")
    m = col_map.get("margin")
    if m:
        return f'ROUND(SUM("{m}"::numeric * COALESCE("{p}"::numeric,1)) / NULLIF(SUM("{p}"::numeric),0) * 100, 2)'
    if p and c:
        return f'ROUND(SUM("{p}"::numeric - "{c}"::numeric) / NULLIF(SUM("{p}"::numeric),0) * 100, 2)'
    return "NULL"


@router.get("/summary")
async def margin_summary(
    entity: str = Query("vendor", description="vendor|customer|category|branch|product|supplier"),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_dato"}

    tname, col_map = await _discover_sales(db)
    if not tname:
        return {"error": "sin_dato", "message": "No se encontró tabla de ventas reconocible"}

    entity_map = {
        "vendor": col_map.get("vendor"),
        "customer": col_map.get("customer"),
        "category": col_map.get("category"),
        "branch": col_map.get("branch"),
        "product": col_map.get("product"),
        "supplier": col_map.get("supplier"),
    }
    group_col = entity_map.get(entity)
    if not group_col:
        return {"error": "sin_dato", "message": f"Columna para '{entity}' no encontrada en la tabla '{tname}'"}

    date_col = col_map.get("date")
    price_col = col_map.get("price")
    margin_expr = _margin_expr(col_map)

    date_filter = f'WHERE "{date_col}" IS NOT NULL' if date_col else "WHERE 1=1"
    date_range_q = f'SELECT MIN("{date_col}"), MAX("{date_col}") FROM {DB_SCHEMA}."{tname}"' if date_col else "SELECT NULL, NULL"

    try:
        dr = await db.execute(text(date_range_q))
        drow = dr.fetchone()
        date_from, date_to = (str(drow[0]) if drow[0] else None), (str(drow[1]) if drow[1] else None)

        q = f"""
            SELECT
                COALESCE("{group_col}"::text, 'Sin dato') as entidad,
                {margin_expr} as margen_pct,
                ROUND(SUM(COALESCE("{price_col}"::numeric,0)),2) as venta_total_mxn,
                COUNT(*) as num_lineas,
                MAX("{date_col}") as ultimo_dato
            FROM {DB_SCHEMA}."{tname}"
            {date_filter}
            GROUP BY "{group_col}"
            ORDER BY venta_total_mxn DESC NULLS LAST
            LIMIT 50
        """
        r = await db.execute(text(q))
        rows = r.fetchall()
        return {
            "entity": entity,
            "table": tname,
            "schema": DB_SCHEMA,
            "date_from": date_from,
            "date_to": date_to,
            "margin_formula": "SUM(margen_monto)/SUM(precio_venta)*100 — ponderado por venta",
            "currency": "MXN",
            "data": [
                {
                    "entidad": row[0],
                    "margen_pct": float(row[1]) if row[1] is not None else None,
                    "venta_total_mxn": float(row[2]) if row[2] is not None else None,
                    "num_lineas": int(row[3]),
                    "ultimo_dato": str(row[4]) if row[4] else None,
                }
                for row in rows
            ],
        }
    except Exception as e:
        return {"error": str(e), "table": tname, "schema": DB_SCHEMA}


@router.get("/trend")
async def margin_trend(
    entity: str = Query("vendor"),
    value: str = Query(..., description="Entity value to filter on"),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_dato"}

    tname, col_map = await _discover_sales(db)
    if not tname:
        return {"error": "sin_dato"}

    entity_col_map = {
        "vendor": col_map.get("vendor"),
        "customer": col_map.get("customer"),
        "category": col_map.get("category"),
        "branch": col_map.get("branch"),
        "product": col_map.get("product"),
        "supplier": col_map.get("supplier"),
    }
    group_col = entity_col_map.get(entity)
    date_col = col_map.get("date")
    price_col = col_map.get("price")
    margin_expr = _margin_expr(col_map)

    if not group_col or not date_col:
        return {"error": "sin_dato"}

    try:
        q = f"""
            SELECT
                DATE_TRUNC('month', "{date_col}") as mes,
                {margin_expr} as margen_pct,
                ROUND(SUM(COALESCE("{price_col}"::numeric,0)),2) as venta_total_mxn
            FROM {DB_SCHEMA}."{tname}"
            WHERE "{group_col}"::text = :val
            GROUP BY 1
            ORDER BY 1
        """
        r = await db.execute(text(q), {"val": value})
        rows = r.fetchall()
        return {
            "entity": entity,
            "value": value,
            "currency": "MXN",
            "margin_formula": "ponderado por venta",
            "data": [
                {"mes": str(row[0])[:7], "margen_pct": float(row[1]) if row[1] else None, "venta_total_mxn": float(row[2]) if row[2] else None}
                for row in rows
            ],
        }
    except Exception as e:
        return {"error": str(e)}
