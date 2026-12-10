"""
/api/discounts — control de descuentos sin aprobación.
Schema: torvalia. Niveles de aprobación: §2.2 POL-FIN-004 v3.2.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/discounts", tags=["discounts"])

# §2.2 POL-FIN-004 v3.2 — niveles de aprobación
APPROVAL_LEVELS = [
    {"nivel": "Vendedor", "max_pct": 10, "aprobador": "Vendedor (autonomía)"},
    {"nivel": "Gerente Comercial", "max_pct": 20, "aprobador": "Gerente Comercial"},
    {"nivel": "Dirección Comercial", "max_pct": 30, "aprobador": "Director Comercial"},
    {"nivel": "Dirección General + Finanzas", "max_pct": 100, "aprobador": "Dir. General y Finanzas"},
]


def get_required_approver(discount_pct: float) -> str:
    for level in APPROVAL_LEVELS:
        if discount_pct <= level["max_pct"]:
            return level["aprobador"]
    return "Dirección General y Finanzas"


@router.get("/unapproved")
async def get_unapproved_discounts(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "data": []}

    r = await db.execute(text(f"""
        SELECT
            sol.line_id,
            sol.order_id,
            so.order_number,
            so.order_date,
            so.channel,
            so.status AS estado_pedido,
            c.name AS cliente,
            c.segment,
            e.full_name AS vendedor,
            p.name AS producto,
            p.category,
            sol.discount_pct,
            sol.list_price,
            sol.unit_price,
            sol.unit_cost,
            sol.qty,
            sol.qty * sol.unit_price AS venta_neta,
            sol.qty * (sol.unit_price - sol.unit_cost) AS margen_mxn,
            (sol.unit_price - sol.unit_cost) / NULLIF(sol.unit_price, 0) * 100 AS margen_pct,
            sol.qty * (sol.list_price - sol.unit_price) AS impacto_descuento_mxn,
            da.approval_id,
            da.max_discount_pct AS descuento_aprobado,
            da.decision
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
          AND so.status != 'cancelled'
        ORDER BY impacto_descuento_mxn DESC
        LIMIT 100
    """))
    rows = r.mappings().all()

    data = []
    for row in rows:
        disc_pct = float(row["discount_pct"] or 0)
        # Determine which level was exceeded
        nivel_requerido = get_required_approver(disc_pct)
        exceso = 0
        for level in reversed(APPROVAL_LEVELS):
            if disc_pct > level["max_pct"]:
                exceso = disc_pct - level["max_pct"]
                break

        data.append({
            "line_id": row["line_id"],
            "order_id": row["order_id"],
            "order_number": row["order_number"],
            "fecha": str(row["order_date"]),
            "estado_pedido": row["estado_pedido"],
            "cliente": row["cliente"],
            "segmento": row["segment"],
            "vendedor": row["vendedor"],
            "producto": row["producto"],
            "categoria": row["category"],
            "discount_pct": disc_pct,
            "exceso_sobre_tope_pct": round(exceso, 2),
            "aprobador_requerido": nivel_requerido,
            "list_price_mxn": float(row["list_price"] or 0),
            "unit_price_mxn": float(row["unit_price"] or 0),
            "unit_cost_mxn": float(row["unit_cost"] or 0),
            "qty": row["qty"],
            "venta_neta_mxn": float(row["venta_neta"] or 0),
            "margen_mxn": float(row["margen_mxn"] or 0),
            "margen_pct": float(row["margen_pct"] or 0),
            "impacto_descuento_mxn": float(row["impacto_descuento_mxn"] or 0),
        })

    # Resumen por mes
    r2 = await db.execute(text(f"""
        SELECT
            DATE_TRUNC('month', so.order_date) AS mes,
            COUNT(*) AS lineas,
            SUM(sol.qty * (sol.list_price - sol.unit_price)) AS impacto_total_mxn,
            AVG(sol.discount_pct) AS descuento_promedio
        FROM {DB_SCHEMA}.sales_order_lines sol
        JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
        LEFT JOIN {DB_SCHEMA}.discount_approvals da ON da.order_id = sol.order_id
            AND da.decision = 'approved' AND da.max_discount_pct >= sol.discount_pct
        WHERE sol.discount_pct > 10 AND da.approval_id IS NULL
          AND so.status != 'cancelled'
        GROUP BY mes ORDER BY mes
    """))
    trend = [{"mes": str(r["mes"])[:7], "lineas": r["lineas"],
              "impacto_mxn": float(r["impacto_total_mxn"] or 0),
              "descuento_promedio": float(r["descuento_promedio"] or 0)}
             for r in r2.mappings().all()]

    return {
        "data": data,
        "trend_mensual": trend,
        "total": len(data),
        "niveles_politica": APPROVAL_LEVELS,
        "politica": "POL-FIN-004 v3.2 §2.2",
        "nota": "Sin registro de aprobación no significa falta confirmada; requiere revisión de Finanzas y Dirección Comercial.",
    }
