"""
/api/discounts — control de descuentos sin aprobación.
Schema: torvalia. Niveles: §2.2 POL-FIN-004 v3.2.

GET /api/discounts?exclude_cancelled=false
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/discounts", tags=["discounts"])

# §2.2 POL-FIN-004 v3.2
DISCOUNT_LEVELS = [
    {"role": "Vendedor", "max_pct": 10, "ref": "§2.2.1 POL-FIN-004 v3.2"},
    {"role": "Gerente Comercial", "max_pct": 20, "ref": "§2.2.2 POL-FIN-004 v3.2"},
    {"role": "Director Comercial", "max_pct": 30, "ref": "§2.2.3 POL-FIN-004 v3.2"},
    {"role": "Dir. General + Finanzas", "max_pct": 100, "ref": "§2.2.4 POL-FIN-004 v3.2"},
]


def _get_level(discount_pct: float):
    for lvl in DISCOUNT_LEVELS:
        if discount_pct <= lvl["max_pct"]:
            return lvl
    return DISCOUNT_LEVELS[-1]


def _get_exceso(discount_pct: float) -> float:
    # Exceso sobre el tope del nivel inmediatamente inferior
    prev_max = 0
    for lvl in DISCOUNT_LEVELS:
        if discount_pct <= lvl["max_pct"]:
            return round(discount_pct - prev_max, 2)
        prev_max = lvl["max_pct"]
    return round(discount_pct - 30, 2)


@router.get("")
async def get_discounts(
    exclude_cancelled: bool = Query(False),
    db: AsyncSession = Depends(get_db)
):
    if db is None:
        return {"error": "sin_dato", "data": []}

    status_filter = "AND so.status != 'cancelled'" if exclude_cancelled else ""

    try:
        r = await db.execute(text(f"""
            SELECT
                sol.line_id,
                sol.order_id,
                so.order_number,
                so.order_date AS fecha,
                so.status AS estado_pedido,
                c.name AS vendedor_cliente,
                e.full_name AS vendedor,
                p.name AS producto,
                p.category,
                sol.discount_pct AS descuento_pct,
                sol.list_price,
                sol.unit_price,
                sol.unit_cost,
                sol.qty,
                sol.qty * sol.unit_price AS importe_mxn,
                sol.qty * (sol.list_price - sol.unit_price) AS impacto_descuento_mxn,
                (sol.unit_price - sol.unit_cost) / NULLIF(sol.unit_price, 0) * 100 AS margen_pct
            FROM {DB_SCHEMA}.sales_order_lines sol
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            JOIN {DB_SCHEMA}.customers c ON c.customer_id = so.customer_id
            JOIN {DB_SCHEMA}.employees e ON e.employee_id = so.sales_rep_id
            JOIN {DB_SCHEMA}.products p ON p.product_id = sol.product_id
            LEFT JOIN {DB_SCHEMA}.discount_approvals da ON da.order_id = sol.order_id
                AND da.decision = 'approved'
                AND da.max_discount_pct >= sol.discount_pct
            WHERE sol.discount_pct > 10
              AND da.approval_id IS NULL
              {status_filter}
            ORDER BY impacto_descuento_mxn DESC
            LIMIT 200
        """))
        rows = r.mappings().all()

        # Date range
        date_r = await db.execute(text(f"""
            SELECT MIN(so.order_date) AS date_from, MAX(so.order_date) AS date_to
            FROM {DB_SCHEMA}.sales_orders so
            JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
            LEFT JOIN {DB_SCHEMA}.discount_approvals da ON da.order_id = sol.order_id
                AND da.decision = 'approved' AND da.max_discount_pct >= sol.discount_pct
            WHERE sol.discount_pct > 10 AND da.approval_id IS NULL
        """))
        dates = date_r.mappings().fetchone()

        # Monthly timeline
        tl_r = await db.execute(text(f"""
            SELECT DATE_TRUNC('month', so.order_date) AS mes, COUNT(*) AS count,
                SUM(sol.qty * (sol.list_price - sol.unit_price)) AS impacto_mxn
            FROM {DB_SCHEMA}.sales_order_lines sol
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            LEFT JOIN {DB_SCHEMA}.discount_approvals da ON da.order_id = sol.order_id
                AND da.decision = 'approved' AND da.max_discount_pct >= sol.discount_pct
            WHERE sol.discount_pct > 10 AND da.approval_id IS NULL
            GROUP BY mes ORDER BY mes
        """))
        timeline = [
            {"mes": str(r["mes"])[:7], "count": r["count"], "impacto_mxn": float(r["impacto_mxn"] or 0)}
            for r in tl_r.mappings().all()
        ]

        data = []
        for row in rows:
            disc = float(row["descuento_pct"] or 0)
            lvl = _get_level(disc)
            data.append({
                "line_id": row["line_id"],
                "order_id": row["order_id"],
                "order_number": row["order_number"],
                "fecha": str(row["fecha"]) if row["fecha"] else None,
                "estado_pedido": row["estado_pedido"],
                "vendedor": row["vendedor"],
                "producto": row["producto"],
                "categoria": row["category"],
                "descuento_pct": round(disc, 2),
                "exceso_sobre_tope_pct": _get_exceso(disc),
                "nivel_requerido": lvl["role"],
                "nivel_ref": lvl["ref"],
                "list_price_mxn": float(row["list_price"] or 0),
                "unit_price_mxn": float(row["unit_price"] or 0),
                "unit_cost_mxn": float(row["unit_cost"] or 0),
                "qty": row["qty"],
                "importe_mxn": float(row["importe_mxn"] or 0),
                "impacto_descuento_mxn": float(row["impacto_descuento_mxn"] or 0),
                "margen_pct": round(float(row["margen_pct"] or 0), 2),
            })

        return {
            "data": data,
            "total": len(data),
            "monthly_timeline": timeline,
            "discount_levels": DISCOUNT_LEVELS,
            "policy_ref": "§2.2",
            "policy_version": "POL-FIN-004 v3.2",
            "date_from": str(dates["date_from"])[:10] if dates and dates["date_from"] else None,
            "date_to": str(dates["date_to"])[:10] if dates and dates["date_to"] else None,
            "nota": "Sin registro de aprobación no significa falta confirmada; requiere revisión de Finanzas y Dirección Comercial.",
        }
    except Exception as e:
        return {"error": str(e), "data": [], "total": 0}
