"""
/api/discounts — discount control vs policy levels.
discount_pct stored as 0-100 scale (e.g. 6.00 = 6%).
Policy levels from POL-FIN-004 §2.2.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from datetime import date

router = APIRouter(prefix="/api/discounts", tags=["discounts"])

POLICY_LEVELS = [
    {"max_pct": 5,   "approver": "Autonomía del vendedor",  "reference": "POL-FIN-004 §2.2.1"},
    {"max_pct": 15,  "approver": "Gerente de sucursal",     "reference": "POL-FIN-004 §2.2.2"},
    {"max_pct": 25,  "approver": "Director comercial",      "reference": "POL-FIN-004 §2.2.3"},
    {"max_pct": 100, "approver": "Finanzas + Consejo",      "reference": "POL-FIN-004 §2.2.4"},
]


def get_policy_level(disc_pct: float):
    """disc_pct is 0-100 scale (e.g. 6.0 = 6%)"""
    for lvl in POLICY_LEVELS:
        if disc_pct <= lvl["max_pct"]:
            return lvl
    return POLICY_LEVELS[-1]


@router.get("/unapproved")
async def get_unapproved_discounts(
    exclude_cancelled: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_base", "items": []}

    try:
        status_filter = "AND so.status NOT IN ('cancelled', 'cancelado')" if exclude_cancelled else ""

        # discount_pct > 5 means >5% (requires approval); impacto = list_price * qty * discount_pct / 100
        r = await db.execute(text(f"""
            SELECT
                sol.line_id,
                so.order_number,
                so.order_date,
                so.status as order_status,
                e.full_name as vendedor,
                p.name as product_name,
                p.category,
                sol.list_price,
                sol.unit_price,
                sol.discount_pct,
                sol.qty,
                ROUND(sol.list_price * sol.qty * sol.discount_pct / 100.0, 2) as impacto_mxn,
                da.approval_id,
                da.decision as approval_decision,
                da.max_discount_pct as approved_max_pct,
                w.name as sucursal
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
            JOIN torvalia.products p ON p.product_id = sol.product_id
            LEFT JOIN torvalia.warehouses w ON w.warehouse_id = so.warehouse_id
            LEFT JOIN torvalia.discount_approvals da ON da.order_id = sol.order_id
            WHERE sol.discount_pct > 5
              AND (da.approval_id IS NULL OR da.decision = 'rejected')
              {status_filter}
            ORDER BY impacto_mxn DESC NULLS LAST
            LIMIT 200
        """))
        rows = r.fetchall()

        # Monthly timeline — discount_pct already 0-100; impacto / 100
        timeline_r = await db.execute(text(f"""
            SELECT
                DATE_TRUNC('month', so.order_date) as mes,
                COUNT(*) as lineas,
                ROUND(SUM(sol.list_price * sol.qty * sol.discount_pct / 100.0), 2) as impacto_mxn,
                ROUND(AVG(sol.discount_pct), 2) as desc_prom_pct
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            LEFT JOIN torvalia.discount_approvals da ON da.order_id = sol.order_id
            WHERE sol.discount_pct > 5
              AND (da.approval_id IS NULL OR da.decision = 'rejected')
              {status_filter}
            GROUP BY 1 ORDER BY 1
        """))
        timeline = [
            {
                "mes": str(tr[0])[:7],
                "lineas": int(tr[1]),
                "impacto_mxn": float(tr[2]) if tr[2] else 0,
                "desc_prom_pct": float(tr[3]) if tr[3] else 0,
            }
            for tr in timeline_r.fetchall()
        ]

        last_date_r = await db.execute(text("SELECT MAX(order_date) FROM torvalia.sales_orders"))
        last_date = last_date_r.scalar()

        items = []
        for row in rows:
            disc_pct = float(row[9]) if row[9] else 0  # already 0-100
            lvl = get_policy_level(disc_pct)
            items.append({
                "line_id": row[0],
                "order_number": row[1],
                "order_date": str(row[2]) if row[2] else None,
                "order_status": row[3],
                "vendedor": row[4],
                "product_name": row[5],
                "category": row[6],
                "list_price_mxn": float(row[7]) if row[7] else None,
                "unit_price_mxn": float(row[8]) if row[8] else None,
                "discount_pct": round(disc_pct, 2),
                "qty": int(row[10]) if row[10] else 0,
                "impacto_mxn": float(row[11]) if row[11] else 0,
                "has_approval": row[12] is not None,
                "approval_decision": row[13],
                "approved_max_pct": float(row[14]) if row[14] else None,
                "sucursal": row[15] or "Sin dato",
                "excess_pct": round(disc_pct - 5, 2),
                "required_approver": lvl["approver"],
                "policy_reference": lvl["reference"],
            })

        total_impact = sum(i["impacto_mxn"] for i in items)

        return {
            "today": str(date.today()),
            "last_data_date": str(last_date) if last_date else None,
            "exclude_cancelled": exclude_cancelled,
            "policy_levels": POLICY_LEVELS,
            "total_items": len(items),
            "total_impact_mxn": round(total_impact, 2),
            "monthly_timeline": timeline,
            "source_note": "discount_pct en escala 0-100 (ej. 6.00 = 6%). Impacto = list_price × qty × discount_pct / 100",
            "source_tables": "torvalia.sales_order_lines + sales_orders + employees + discount_approvals",
            "items": items,
        }
    except Exception as e:
        return {"error": str(e), "items": []}
