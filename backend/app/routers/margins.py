"""
/api/margins — fichas de tendencia de margen.
Schema: torvalia. Margen ponderado por venta, no promedio simple.

GET /api/margins/summary?entity=vendor|customer|category|branch|product|supplier
GET /api/margins/trend?entity=vendor&value=<name>
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from typing import Optional

router = APIRouter(prefix="/api/margins", tags=["margins"])

MARGIN_FORMULA = "SUM((unit_price-unit_cost)*qty) / SUM(unit_price*qty) * 100"
CURRENCY = "MXN"


def _entity_query(entity: str) -> Optional[str]:
    if entity == "vendor":
        return f"""
            SELECT e.full_name AS entidad,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                COUNT(DISTINCT sol.line_id) AS num_lineas,
                MAX(so.order_date) AS ultimo_dato
            FROM {DB_SCHEMA}.employees e
            JOIN {DB_SCHEMA}.sales_orders so ON so.sales_rep_id = e.employee_id
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
            WHERE so.status != 'cancelled'
            GROUP BY e.full_name
            ORDER BY margen_total_mxn DESC
        """
    elif entity == "customer":
        return f"""
            SELECT c.name AS entidad,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                COUNT(DISTINCT sol.line_id) AS num_lineas,
                MAX(so.order_date) AS ultimo_dato
            FROM {DB_SCHEMA}.customers c
            JOIN {DB_SCHEMA}.sales_orders so ON so.customer_id = c.customer_id
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
            WHERE so.status != 'cancelled'
            GROUP BY c.name
            ORDER BY margen_total_mxn DESC
            LIMIT 50
        """
    elif entity == "category":
        return f"""
            SELECT p.category AS entidad,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                COUNT(DISTINCT sol.line_id) AS num_lineas,
                MAX(so.order_date) AS ultimo_dato
            FROM {DB_SCHEMA}.products p
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.product_id = p.product_id
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            WHERE so.status != 'cancelled'
            GROUP BY p.category
            ORDER BY margen_total_mxn DESC
        """
    elif entity == "branch":
        return f"""
            SELECT w.name AS entidad,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                COUNT(DISTINCT sol.line_id) AS num_lineas,
                MAX(so.order_date) AS ultimo_dato
            FROM {DB_SCHEMA}.warehouses w
            JOIN {DB_SCHEMA}.sales_orders so ON so.warehouse_id = w.warehouse_id
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
            WHERE so.status != 'cancelled'
            GROUP BY w.name
            ORDER BY margen_total_mxn DESC
        """
    elif entity == "product":
        return f"""
            SELECT p.name AS entidad,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                COUNT(DISTINCT sol.line_id) AS num_lineas,
                MAX(so.order_date) AS ultimo_dato
            FROM {DB_SCHEMA}.products p
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.product_id = p.product_id
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            WHERE so.status != 'cancelled'
            GROUP BY p.name
            ORDER BY margen_total_mxn DESC
            LIMIT 50
        """
    elif entity == "supplier":
        return f"""
            SELECT s.name AS entidad,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                COUNT(DISTINCT sol.line_id) AS num_lineas,
                MAX(so.order_date) AS ultimo_dato
            FROM {DB_SCHEMA}.suppliers s
            JOIN {DB_SCHEMA}.products p ON p.supplier_id = s.supplier_id
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.product_id = p.product_id
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            WHERE so.status != 'cancelled'
            GROUP BY s.name
            ORDER BY margen_total_mxn DESC
        """
    return None


@router.get("/summary")
async def get_margin_summary(
    entity: str = Query("vendor"),
    db: AsyncSession = Depends(get_db)
):
    if db is None:
        return {"error": "sin_dato", "data": []}

    sql = _entity_query(entity)
    if not sql:
        return {"error": "sin_dato", "message": f"Entidad '{entity}' no reconocida. Usa: vendor, customer, category, branch, product, supplier", "data": []}

    try:
        r = await db.execute(text(sql))
        rows = r.mappings().all()

        # Date range
        date_r = await db.execute(text(f"""
            SELECT MIN(order_date) AS date_from, MAX(order_date) AS date_to
            FROM {DB_SCHEMA}.sales_orders WHERE status != 'cancelled'
        """))
        dates = date_r.mappings().fetchone()

        return {
            "entity": entity,
            "data": [{
                "entidad": row["entidad"],
                "venta_total_mxn": float(row["venta_total_mxn"] or 0),
                "costo_total_mxn": float(row["costo_total_mxn"] or 0),
                "margen_total_mxn": float(row["margen_total_mxn"] or 0),
                "margen_pct": round(float(row["margen_pct"] or 0), 2),
                "num_lineas": int(row["num_lineas"] or 0),
                "ultimo_dato": str(row["ultimo_dato"])[:10] if row["ultimo_dato"] else None,
            } for row in rows],
            "date_from": str(dates["date_from"])[:10] if dates["date_from"] else None,
            "date_to": str(dates["date_to"])[:10] if dates["date_to"] else None,
            "margin_formula": MARGIN_FORMULA,
            "currency": CURRENCY,
            "table": f"{DB_SCHEMA}.sales_order_lines + sales_orders",
            "nota": "Margen ponderado por venta. Excluye pedidos cancelados.",
        }
    except Exception as e:
        return {"error": str(e), "data": []}


@router.get("/trend")
async def get_margin_trend(
    entity: str = Query("vendor"),
    value: str = Query(""),
    months: int = Query(12, ge=1, le=36),
    db: AsyncSession = Depends(get_db)
):
    if db is None:
        return {"error": "sin_dato", "data": []}
    if not value:
        return {"error": "sin_dato", "message": "Parámetro 'value' requerido", "data": []}

    # Build join and filter based on entity
    if entity == "vendor":
        join = f"JOIN {DB_SCHEMA}.employees e ON e.employee_id = so.sales_rep_id"
        where = "AND e.full_name = :val"
    elif entity == "customer":
        join = f"JOIN {DB_SCHEMA}.customers c ON c.customer_id = so.customer_id"
        where = "AND c.name = :val"
    elif entity == "category":
        join = f"JOIN {DB_SCHEMA}.products p ON p.product_id = sol.product_id"
        where = "AND p.category = :val"
    elif entity == "branch":
        join = f"JOIN {DB_SCHEMA}.warehouses w ON w.warehouse_id = so.warehouse_id"
        where = "AND w.name = :val"
    elif entity == "product":
        join = f"JOIN {DB_SCHEMA}.products p ON p.product_id = sol.product_id"
        where = "AND p.name = :val"
    elif entity == "supplier":
        join = f"""JOIN {DB_SCHEMA}.products p ON p.product_id = sol.product_id
                   JOIN {DB_SCHEMA}.suppliers s ON s.supplier_id = p.supplier_id"""
        where = "AND s.name = :val"
    else:
        return {"error": "sin_dato", "message": f"Entidad '{entity}' no reconocida", "data": []}

    try:
        r = await db.execute(text(f"""
            SELECT
                DATE_TRUNC('month', so.order_date) AS mes,
                SUM(sol.qty * sol.unit_price) AS venta_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                AVG(sol.discount_pct) AS descuento_promedio
            FROM {DB_SCHEMA}.sales_orders so
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
            {join}
            WHERE so.status != 'cancelled'
              AND so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders)
                                    - INTERVAL '1 month' * :months
              {where}
            GROUP BY mes
            ORDER BY mes
        """), {"val": value, "months": months})
        rows = r.mappings().all()

        return {
            "entity": entity,
            "value": value,
            "data": [{
                "mes": str(row["mes"])[:7],
                "venta_mxn": float(row["venta_mxn"] or 0),
                "costo_mxn": float(row["costo_mxn"] or 0),
                "margen_mxn": float(row["margen_mxn"] or 0),
                "margen_pct": round(float(row["margen_pct"] or 0), 2),
                "descuento_promedio": round(float(row["descuento_promedio"] or 0), 2),
            } for row in rows],
            "margin_formula": MARGIN_FORMULA,
            "currency": CURRENCY,
            "nota": f"Últimos {months} meses desde el último dato.",
        }
    except Exception as e:
        return {"error": str(e), "data": []}
