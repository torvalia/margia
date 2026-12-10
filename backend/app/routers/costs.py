"""
/api/costs — alzas de costo de proveedores.
Schema: torvalia. Umbral de alza: §2.3 POL-FIN-004 v3.2 (5%).
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/costs", tags=["costs"])

COST_INCREASE_THRESHOLD_PCT = 5.0  # §2.3 POL-FIN-004 v3.2
NOTICE_DAYS = 5     # días hábiles para aviso al cliente
REVIEW_DAYS = 30    # días para revisión de lista de precios


@router.get("/increases")
async def get_cost_increases(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "data": []}

    r = await db.execute(text(f"""
        WITH cost_history AS (
            SELECT
                product_id,
                unit_cost,
                effective_date,
                LAG(unit_cost) OVER (PARTITION BY product_id ORDER BY effective_date) AS prev_cost,
                LAG(effective_date) OVER (PARTITION BY product_id ORDER BY effective_date) AS prev_date
            FROM {DB_SCHEMA}.product_cost_history
        ),
        significant_increases AS (
            SELECT
                ch.product_id,
                ch.unit_cost AS costo_nuevo,
                ch.prev_cost AS costo_anterior,
                ch.effective_date AS fecha_alza,
                ch.prev_date AS fecha_anterior,
                (ch.unit_cost - ch.prev_cost) / NULLIF(ch.prev_cost, 0) * 100 AS pct_alza,
                (CURRENT_DATE - ch.effective_date) AS dias_transcurridos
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
            s.name AS proveedor,
            (p.list_price - si.costo_nuevo) / NULLIF(p.list_price, 0) * 100 AS margen_actual_pct,
            (p.list_price - si.costo_anterior) / NULLIF(p.list_price, 0) * 100 AS margen_anterior_pct
        FROM significant_increases si
        JOIN {DB_SCHEMA}.products p ON p.product_id = si.product_id
        JOIN {DB_SCHEMA}.suppliers s ON s.supplier_id = p.supplier_id
        ORDER BY pct_alza DESC
        LIMIT 50
    """), {"threshold": COST_INCREASE_THRESHOLD_PCT})
    rows = r.mappings().all()

    data = []
    for row in rows:
        dias = int(row["dias_transcurridos"]) if row["dias_transcurridos"] else 0
        # Días hábiles aproximados (excluye fines de semana)
        dias_habiles = int(dias * 5 / 7)
        precio_recuperacion = float(row["costo_nuevo"]) / (1 - 0.20)  # recupera 20% margen

        data.append({
            "producto_id": row["product_id"],
            "producto": row["producto"],
            "sku": row["sku"],
            "categoria": row["category"],
            "proveedor": row["proveedor"],
            "costo_anterior_mxn": float(row["costo_anterior"] or 0),
            "costo_nuevo_mxn": float(row["costo_nuevo"] or 0),
            "pct_alza": float(row["pct_alza"] or 0),
            "fecha_alza": str(row["fecha_alza"]),
            "dias_transcurridos": dias,
            "dias_habiles_transcurridos": dias_habiles,
            "plazo_aviso_excedido": dias_habiles > NOTICE_DAYS,
            "plazo_revision_excedido": dias > REVIEW_DAYS,
            "precio_lista_actual_mxn": float(row["list_price"] or 0),
            "margen_actual_pct": float(row["margen_actual_pct"] or 0),
            "margen_anterior_pct": float(row["margen_anterior_pct"] or 0),
            "precio_sugerido_mxn": round(precio_recuperacion, 2),
            "severidad": "critica" if float(row["pct_alza"] or 0) > 15 else "alta" if float(row["pct_alza"] or 0) > 8 else "media",
        })

    return {
        "data": data,
        "umbral_pct": COST_INCREASE_THRESHOLD_PCT,
        "politica": "POL-FIN-004 v3.2 §2.3",
        "plazo_aviso_dias_habiles": NOTICE_DAYS,
        "plazo_revision_dias": REVIEW_DAYS,
        "total": len(data),
    }
