"""
/api/costs — cost increase detection and management.
Uses: torvalia.product_cost_history + products + suppliers + sales_order_lines
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from datetime import date

router = APIRouter(prefix="/api/costs", tags=["costs"])

POLICY_THRESHOLD_PCT = 3.0  # POL-FIN-004 §3.1
NOTICE_DAYS = 5              # POL-FIN-004 §3.2 — business days
REVIEW_DAYS = 30             # POL-FIN-004 §3.3


@router.get("/increases")
async def get_cost_increases(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_base", "increases": []}

    try:
        r = await db.execute(text("""
            SELECT
                p.product_id,
                p.name as product_name,
                p.sku,
                p.category,
                s.name as supplier_name,
                p.standard_cost as current_std_cost,
                pch.unit_cost as new_cost,
                pch.effective_date,
                ROUND((pch.unit_cost - p.standard_cost) / NULLIF(p.standard_cost, 0) * 100, 2) as pct_increase,
                p.list_price as current_list_price,
                ROUND(p.list_price * (p.standard_cost / NULLIF(p.standard_cost,0)), 2) as suggested_list_price,
                CURRENT_DATE - pch.effective_date::date as days_since_increase,
                COALESCE(SUM(sol.qty * (pch.unit_cost - sol.unit_cost)) FILTER (WHERE sol.unit_cost < pch.unit_cost AND sol.unit_cost > 0), 0) as absorbed_mxn
            FROM torvalia.product_cost_history pch
            JOIN torvalia.products p ON p.product_id = pch.product_id
            LEFT JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id
            LEFT JOIN torvalia.sales_order_lines sol ON sol.product_id = pch.product_id
            WHERE pch.unit_cost > p.standard_cost * (1 + :threshold / 100.0)
            GROUP BY p.product_id, p.name, p.sku, p.category, s.name,
                     p.standard_cost, pch.unit_cost, pch.effective_date, p.list_price
            ORDER BY absorbed_mxn DESC NULLS LAST
        """), {"threshold": POLICY_THRESHOLD_PCT})

        rows = r.fetchall()

        last_date_r = await db.execute(text("SELECT MAX(effective_date) FROM torvalia.product_cost_history"))
        last_date = last_date_r.scalar()

        increases = []
        for row in rows:
            days = int(row[11]) if row[11] is not None else 0
            absorbed = float(row[12]) if row[12] else 0
            pct = float(row[8]) if row[8] else 0
            severity = "critica" if absorbed > 100000 else "alta" if absorbed > 30000 else "media" if pct > 10 else "baja"

            increases.append({
                "product_id": row[0],
                "product_name": row[1],
                "sku": row[2],
                "category": row[3],
                "supplier_name": row[4] or "Sin dato",
                "current_std_cost_mxn": float(row[5]) if row[5] else None,
                "new_cost_mxn": float(row[6]) if row[6] else None,
                "pct_increase": pct,
                "effective_date": str(row[7]) if row[7] else None,
                "current_list_price_mxn": float(row[9]) if row[9] else None,
                "days_since_increase": days,
                "days_vs_notice_limit": days - NOTICE_DAYS,
                "days_vs_review_limit": days - REVIEW_DAYS,
                "absorbed_mxn": absorbed,
                "severity": severity,
                "severity_color": "#7c3aed" if severity == "critica" else "#ef4444" if severity == "alta" else "#f97316" if severity == "media" else "#eab308",
                "policy_reference": "POL-FIN-004 §3.1-3.3",
                "threshold_used_pct": POLICY_THRESHOLD_PCT,
            })

        return {
            "today": str(date.today()),
            "last_data_date": str(last_date) if last_date else None,
            "policy": {
                "threshold_pct": POLICY_THRESHOLD_PCT,
                "notice_days": NOTICE_DAYS,
                "review_days": REVIEW_DAYS,
                "reference": "POL-FIN-004 §3.1-3.3",
            },
            "total": len(increases),
            "source_tables": "torvalia.product_cost_history + products + suppliers + sales_order_lines",
            "increases": increases,
        }
    except Exception as e:
        return {"error": str(e), "increases": []}
