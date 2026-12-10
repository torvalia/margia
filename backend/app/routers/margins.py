"""
/api/margins — fichas de tendencia de margen.
Schema: torvalia. Margen ponderado por venta, no promedio simple.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from typing import Optional

router = APIRouter(prefix="/api/margins", tags=["margins"])


@router.get("/summary")
async def get_margin_summary(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato"}

    r = await db.execute(text(f"""
        SELECT
            MAX(so.order_date) AS last_date,
            SUM(sol.qty * sol.unit_price) AS venta_total,
            SUM(sol.qty * sol.unit_cost) AS costo_total,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct
        FROM {DB_SCHEMA}.sales_order_lines sol
        JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
        WHERE so.status != 'cancelled'
    """))
    row = r.mappings().fetchone()
    return {
        "last_date": str(row["last_date"])[:10] if row["last_date"] else None,
        "venta_total_mxn": float(row["venta_total"] or 0),
        "costo_total_mxn": float(row["costo_total"] or 0),
        "margen_total_mxn": float(row["margen_total"] or 0),
        "margen_pct": float(row["margen_pct"] or 0),
        "nota": "Margen ponderado por venta. Excluye pedidos cancelados.",
        "fuente": "torvalia.sales_order_lines JOIN sales_orders",
        "formula": "(unit_price - unit_cost) * qty / SUM(unit_price * qty)",
    }


@router.get("/by-seller")
async def get_margins_by_seller(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "data": []}

    r = await db.execute(text(f"""
        SELECT
            e.employee_id,
            e.full_name,
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty * sol.unit_price) AS venta_mxn,
            SUM(sol.qty * sol.unit_cost) AS costo_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
            AVG(sol.discount_pct) AS descuento_promedio,
            MAX(so.order_date) AS ultimo_pedido
        FROM {DB_SCHEMA}.employees e
        JOIN {DB_SCHEMA}.sales_orders so ON so.sales_rep_id = e.employee_id
        JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
        WHERE so.status != 'cancelled'
        GROUP BY e.employee_id, e.full_name
        ORDER BY margen_mxn DESC
    """))
    rows = r.mappings().all()
    return {
        "data": [{
            "id": row["employee_id"],
            "nombre": row["full_name"],
            "pedidos": row["pedidos"],
            "venta_mxn": float(row["venta_mxn"] or 0),
            "costo_mxn": float(row["costo_mxn"] or 0),
            "margen_mxn": float(row["margen_mxn"] or 0),
            "margen_pct": float(row["margen_pct"] or 0),
            "descuento_promedio": float(row["descuento_promedio"] or 0),
            "ultimo_pedido": str(row["ultimo_pedido"])[:10] if row["ultimo_pedido"] else None,
        } for row in rows],
        "fuente": "torvalia.sales_order_lines JOIN sales_orders JOIN employees",
        "formula": "margen_pct = SUM((unit_price-unit_cost)*qty) / SUM(unit_price*qty) * 100",
    }


@router.get("/by-customer")
async def get_margins_by_customer(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "data": []}

    r = await db.execute(text(f"""
        SELECT
            c.customer_id,
            c.name,
            c.segment,
            c.city,
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty * sol.unit_price) AS venta_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
            AVG(sol.discount_pct) AS descuento_promedio
        FROM {DB_SCHEMA}.customers c
        JOIN {DB_SCHEMA}.sales_orders so ON so.customer_id = c.customer_id
        JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
        WHERE so.status != 'cancelled'
        GROUP BY c.customer_id, c.name, c.segment, c.city
        ORDER BY margen_mxn DESC
        LIMIT 50
    """))
    rows = r.mappings().all()
    return {
        "data": [{
            "id": row["customer_id"],
            "nombre": row["name"],
            "segmento": row["segment"],
            "ciudad": row["city"],
            "pedidos": row["pedidos"],
            "venta_mxn": float(row["venta_mxn"] or 0),
            "margen_mxn": float(row["margen_mxn"] or 0),
            "margen_pct": float(row["margen_pct"] or 0),
            "descuento_promedio": float(row["descuento_promedio"] or 0),
        } for row in rows],
        "fuente": "torvalia.sales_order_lines JOIN sales_orders JOIN customers",
    }


@router.get("/by-category")
async def get_margins_by_category(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "data": []}

    r = await db.execute(text(f"""
        SELECT
            p.category,
            COUNT(DISTINCT p.product_id) AS productos,
            SUM(sol.qty * sol.unit_price) AS venta_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct
        FROM {DB_SCHEMA}.products p
        JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.product_id = p.product_id
        JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
        WHERE so.status != 'cancelled'
        GROUP BY p.category
        ORDER BY margen_mxn DESC
    """))
    rows = r.mappings().all()
    return {
        "data": [{
            "categoria": row["category"],
            "productos": row["productos"],
            "venta_mxn": float(row["venta_mxn"] or 0),
            "margen_mxn": float(row["margen_mxn"] or 0),
            "margen_pct": float(row["margen_pct"] or 0),
        } for row in rows],
        "fuente": "torvalia.sales_order_lines JOIN products",
    }


@router.get("/trend")
async def get_margin_trend(
    months: int = Query(12, ge=1, le=36),
    db: AsyncSession = Depends(get_db)
):
    if db is None:
        return {"error": "sin_dato", "data": []}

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
        WHERE so.status != 'cancelled'
          AND so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders)
                                - INTERVAL '1 month' * :months
        GROUP BY mes
        ORDER BY mes
    """), {"months": months})
    rows = r.mappings().all()
    return {
        "data": [{
            "mes": str(row["mes"])[:7],
            "venta_mxn": float(row["venta_mxn"] or 0),
            "costo_mxn": float(row["costo_mxn"] or 0),
            "margen_mxn": float(row["margen_mxn"] or 0),
            "margen_pct": float(row["margen_pct"] or 0),
            "descuento_promedio": float(row["descuento_promedio"] or 0),
        } for row in rows],
        "nota": f"Últimos {months} meses desde el último dato. Periodos incompletos marcados.",
        "fuente": "torvalia.sales_orders + sales_order_lines",
    }
