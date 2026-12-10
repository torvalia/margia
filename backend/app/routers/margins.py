"""
/api/margins — margin analysis by entity.
Uses real TORVALIA schema: torvalia.sales_order_lines + sales_orders + employees + customers + products + warehouses.
Weighted margin = SUM(unit_price*qty - unit_cost*qty) / SUM(unit_price*qty) * 100
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db

router = APIRouter(prefix="/api/margins", tags=["margins"])

ENTITY_QUERIES = {
    "vendor": {
        "label": "Vendedor",
        "group_col": "e.full_name",
        "join": """
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
        """,
        "date_col": "so.order_date",
    },
    "customer": {
        "label": "Cliente",
        "group_col": "c.name",
        "join": """
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            JOIN torvalia.customers c ON c.customer_id = so.customer_id
        """,
        "date_col": "so.order_date",
    },
    "category": {
        "label": "Categoría",
        "group_col": "p.category",
        "join": """
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.products p ON p.product_id = sol.product_id
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        """,
        "date_col": "so.order_date",
    },
    "branch": {
        "label": "Sucursal",
        "group_col": "w.name",
        "join": """
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            JOIN torvalia.warehouses w ON w.warehouse_id = so.warehouse_id
        """,
        "date_col": "so.order_date",
    },
    "product": {
        "label": "Producto",
        "group_col": "p.name",
        "join": """
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.products p ON p.product_id = sol.product_id
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        """,
        "date_col": "so.order_date",
    },
    "supplier": {
        "label": "Proveedor",
        "group_col": "s.name",
        "join": """
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.products p ON p.product_id = sol.product_id
            JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
        """,
        "date_col": "so.order_date",
    },
}

MARGIN_EXPR = "ROUND(SUM(sol.unit_price * sol.qty - sol.unit_cost * sol.qty) / NULLIF(SUM(sol.unit_price * sol.qty), 0) * 100, 2)"
REVENUE_EXPR = "ROUND(SUM(sol.unit_price * sol.qty), 2)"


@router.get("/summary")
async def margin_summary(
    entity: str = Query("vendor"),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_base", "message": "Base de datos no disponible"}

    cfg = ENTITY_QUERIES.get(entity)
    if not cfg:
        return {"error": "entidad_invalida", "message": f"Entidad '{entity}' no válida. Opciones: {list(ENTITY_QUERIES.keys())}"}

    try:
        dr = await db.execute(text(f"SELECT MIN(so.order_date), MAX(so.order_date) {cfg['join']}"))
        drow = dr.fetchone()
        date_from = str(drow[0]) if drow and drow[0] else None
        date_to = str(drow[1]) if drow and drow[1] else None

        q = f"""
            SELECT
                COALESCE({cfg['group_col']}::text, 'Sin dato') as entidad,
                {MARGIN_EXPR} as margen_pct,
                {REVENUE_EXPR} as venta_total_mxn,
                COUNT(*) as num_lineas,
                MAX({cfg['date_col']}) as ultimo_dato
            {cfg['join']}
            GROUP BY {cfg['group_col']}
            ORDER BY venta_total_mxn DESC NULLS LAST
            LIMIT 50
        """
        r = await db.execute(text(q))
        rows = r.fetchall()
        return {
            "entity": entity,
            "label": cfg["label"],
            "date_from": date_from,
            "date_to": date_to,
            "margin_formula": "SUM(unit_price*qty - unit_cost*qty) / SUM(unit_price*qty) × 100 — ponderado por venta",
            "currency": "MXN",
            "source_tables": "torvalia.sales_order_lines + sales_orders + " + cfg["label"].lower() + "s",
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
        return {"error": str(e), "entity": entity}


@router.get("/trend")
async def margin_trend(
    entity: str = Query("vendor"),
    value: str = Query(..., description="Entity value to filter on"),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_base"}

    cfg = ENTITY_QUERIES.get(entity)
    if not cfg:
        return {"error": "entidad_invalida"}

    try:
        q = f"""
            SELECT
                DATE_TRUNC('month', {cfg['date_col']}) as mes,
                {MARGIN_EXPR} as margen_pct,
                {REVENUE_EXPR} as venta_total_mxn,
                COUNT(*) as num_lineas
            {cfg['join']}
            WHERE {cfg['group_col']}::text = :val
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
                {
                    "mes": str(row[0])[:7],
                    "margen_pct": float(row[1]) if row[1] is not None else None,
                    "venta_total_mxn": float(row[2]) if row[2] is not None else None,
                    "num_lineas": int(row[3]),
                }
                for row in rows
            ],
        }
    except Exception as e:
        return {"error": str(e)}
