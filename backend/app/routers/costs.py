"""
/api/costs — cost increase detection and management.
Uses LAG() over product_cost_history to find real increases between consecutive entries.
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
            WITH ranked AS (
                SELECT product_id, unit_cost, effective_date,
                       LAG(unit_cost) OVER (PARTITION BY product_id ORDER BY effective_date) as prev_cost,
                       LAG(effective_date) OVER (PARTITION BY product_id ORDER BY effective_date) as prev_date
                FROM torvalia.product_cost_history
            ),
            increases AS (
                SELECT r.product_id,
                       r.prev_cost, r.unit_cost as new_cost,
                       r.effective_date, r.prev_date,
                       ROUND((r.unit_cost - r.prev_cost)/NULLIF(r.prev_cost,0)*100,2) as pct_increase
                FROM ranked r
                WHERE r.prev_cost IS NOT NULL
                  AND r.unit_cost > r.prev_cost * (1 + :threshold / 100.0)
            )
            SELECT
                p.product_id, p.name, p.sku, p.category,
                s.name as supplier_name,
                i.prev_cost, i.new_cost, i.effective_date, i.pct_increase,
                p.list_price,
                CURRENT_DATE - i.effective_date as days_since,
                COALESCE(
                  ROUND(SUM(sol.qty * (i.new_cost - sol.unit_cost))
                        FILTER (WHERE sol.unit_cost BETWEEN i.prev_cost AND i.new_cost), 2),
                  0
                ) as absorbed_mxn
            FROM increases i
            JOIN torvalia.products p ON p.product_id = i.product_id
            LEFT JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id
            LEFT JOIN torvalia.sales_order_lines sol ON sol.product_id = i.product_id
            GROUP BY p.product_id, p.name, p.sku, p.category, s.name,
                     i.prev_cost, i.new_cost, i.effective_date, i.pct_increase, p.list_price
            ORDER BY pct_increase DESC NULLS LAST
        """), {"threshold": POLICY_THRESHOLD_PCT})

        rows = r.fetchall()

        last_date_r = await db.execute(text("SELECT MAX(effective_date) FROM torvalia.product_cost_history"))
        last_date = last_date_r.scalar()

        increases = []
        for row in rows:
            pct = float(row[8]) if row[8] else 0
            days = int(row[10]) if row[10] is not None else 0
            absorbed = float(row[11]) if row[11] else 0
            severity = "critica" if pct > 20 else "alta" if pct > 10 else "media" if pct > 5 else "baja"
            prev_cost = float(row[5]) if row[5] else 0
            new_cost = float(row[6]) if row[6] else 0
            list_price = float(row[9]) if row[9] else 0
            # Suggested price: maintain same margin ratio
            suggested_price = round(list_price * (new_cost / prev_cost), 2) if prev_cost > 0 else list_price

            increases.append({
                "product_id": row[0],
                "product_name": row[1],
                "sku": row[2],
                "category": row[3],
                "supplier_name": row[4] or "Sin dato",
                "prev_cost_mxn": prev_cost,
                "new_cost_mxn": new_cost,
                "pct_increase": pct,
                "effective_date": str(row[7]) if row[7] else None,
                "current_list_price_mxn": list_price,
                "suggested_list_price_mxn": suggested_price,
                "days_since_increase": days,
                "days_vs_notice_limit": days - NOTICE_DAYS,
                "days_vs_review_limit": days - REVIEW_DAYS,
                "notice_overdue": days > NOTICE_DAYS,
                "review_overdue": days > REVIEW_DAYS,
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
            "source_note": "Alzas detectadas comparando entradas consecutivas por producto (LAG). Sin_base si no hay historial.",
            "source_tables": "torvalia.product_cost_history (LAG) + products + suppliers",
            "increases": increases,
        }
    except Exception as e:
        return {"error": str(e), "increases": []}
