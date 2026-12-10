"""
/api/costs — alzas de costo de proveedores.
Schema: torvalia. Umbral: §2.3 POL-FIN-004 v3.2 (5%).

GET /api/costs
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/costs", tags=["costs"])

THRESHOLD_PCT = 5.0       # §2.3 POL-FIN-004 v3.2
NOTICE_BUSINESS_DAYS = 5  # §2.3
LIST_REVIEW_DAYS = 30     # §2.3
MARGIN_TARGET = 0.20      # 20% — §2.1

SEVERITY_COLORS = {
    "crítica": "#dc2626",
    "alta": "#ea580c",
    "media": "#d97706",
}


def _severity(pct: float) -> str:
    if pct > 15:
        return "crítica"
    if pct > 8:
        return "alta"
    return "media"


@router.get("")
async def get_costs(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "data": []}

    try:
        r = await db.execute(text(f"""
            WITH cost_history AS (
                SELECT
                    product_id, unit_cost, effective_date,
                    LAG(unit_cost) OVER (PARTITION BY product_id ORDER BY effective_date) AS prev_cost,
                    LAG(effective_date) OVER (PARTITION BY product_id ORDER BY effective_date) AS prev_date
                FROM {DB_SCHEMA}.product_cost_history
            ),
            significant AS (
                SELECT
                    ch.product_id,
                    ch.unit_cost AS costo_nuevo,
                    ch.prev_cost AS costo_anterior,
                    ch.effective_date AS fecha_alza,
                    ch.prev_date AS fecha_anterior,
                    (ch.unit_cost - ch.prev_cost) / NULLIF(ch.prev_cost, 0) * 100 AS pct_alza,
                    CURRENT_DATE - ch.effective_date AS dias_transcurridos
                FROM cost_history ch
                WHERE ch.prev_cost IS NOT NULL
                  AND (ch.unit_cost - ch.prev_cost) / NULLIF(ch.prev_cost, 0) * 100 >= :threshold
            )
            SELECT
                si.*,
                p.name AS producto,
                p.sku,
                p.category,
                p.list_price,
                p.supplier_id,
                p.standard_cost,
                s.name AS proveedor,
                (p.list_price - si.costo_nuevo) / NULLIF(p.list_price, 0) * 100 AS margen_actual_pct,
                (p.list_price - si.costo_anterior) / NULLIF(p.list_price, 0) * 100 AS margen_anterior_pct
            FROM significant si
            JOIN {DB_SCHEMA}.products p ON p.product_id = si.product_id
            JOIN {DB_SCHEMA}.suppliers s ON s.supplier_id = p.supplier_id
            ORDER BY pct_alza DESC
            LIMIT 50
        """), {"threshold": THRESHOLD_PCT})
        rows = r.mappings().all()

        data = []
        for row in rows:
            dias = int(row["dias_transcurridos"]) if row["dias_transcurridos"] else 0
            dias_habiles = int(dias * 5 / 7)
            incremento = float(row["pct_alza"] or 0)
            costo_nuevo = float(row["costo_nuevo"] or 0)
            precio_propuesto = round(costo_nuevo / (1 - MARGIN_TARGET), 2) if costo_nuevo > 0 else None
            sev = _severity(incremento)

            data.append({
                "producto_id": row["product_id"],
                "producto": row["producto"],
                "sku": row["sku"],
                "categoria": row["category"],
                "proveedor": row["proveedor"],
                "costo_anterior_mxn": float(row["costo_anterior"] or 0),
                "costo_nuevo_mxn": costo_nuevo,
                "incremento_pct": round(incremento, 2),
                "fecha_alza": str(row["fecha_alza"]) if row["fecha_alza"] else None,
                "dias_transcurridos": dias,
                "dias_habiles_transcurridos": dias_habiles,
                "plazo_aviso_dias_habiles": NOTICE_BUSINESS_DAYS,
                "aviso_vencido": dias_habiles > NOTICE_BUSINESS_DAYS,
                "revision_vencida": dias > LIST_REVIEW_DAYS,
                "precio_lista_actual_mxn": float(row["list_price"] or 0),
                "margen_actual_pct": round(float(row["margen_actual_pct"] or 0), 2),
                "margen_anterior_pct": round(float(row["margen_anterior_pct"] or 0), 2),
                "precio_lista_propuesto_mxn": precio_propuesto,
                "formula_precio_propuesto": f"costo_nuevo / (1 - {int(MARGIN_TARGET*100)}%) = {precio_propuesto} MXN",
                "severidad": sev,
                "severidad_color": SEVERITY_COLORS.get(sev, "#d97706"),
                "severidad_ref": "§2.3 POL-FIN-004 v3.2",
            })

        return {
            "data": data,
            "total": len(data),
            "threshold_pct": THRESHOLD_PCT,
            "notice_business_days": NOTICE_BUSINESS_DAYS,
            "list_review_days": LIST_REVIEW_DAYS,
            "policy_ref": "§2.3 POL-FIN-004 v3.2",
            "margin_target_pct": int(MARGIN_TARGET * 100),
        }
    except Exception as e:
        return {"error": str(e), "data": [], "total": 0}
