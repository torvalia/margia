"""
/api/alerts — attention tray: alerts ordered by financial impact.
Reads from DB; returns "sin_dato" fields when tables are absent.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from app import policy as pol
from typing import Optional
import json

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

_COMMON_SALES_CANDIDATES = [
    "ventas", "pedidos", "ordenes", "sales", "orders", "lineas_pedido",
    "detalle_pedido", "order_lines", "sale_lines",
]
_COMMON_COST_CANDIDATES = [
    "costos_proveedor", "alzas_costo", "costo_historico", "cost_history",
    "supplier_costs", "proveedores_costo",
]


async def _find_table(db: AsyncSession, candidates: list[str]) -> Optional[str]:
    result = await db.execute(text("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='torvalia' AND table_type='BASE TABLE'
          AND table_name = ANY(:names)
        LIMIT 1
    """), {"names": candidates})
    row = result.fetchone()
    return row[0] if row else None


async def _get_columns(db: AsyncSession, table: str) -> list[str]:
    result = await db.execute(text("""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema='torvalia' AND table_name=:t
    """), {"t": table})
    return [r[0] for r in result.fetchall()]


@router.get("")
async def get_alerts(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"alerts": [], "error": "sin_dato", "message": "DATABASE_URL no configurado"}

    alerts = []
    try:
        # Discover sales table
        sales_table = await _find_table(db, _COMMON_SALES_CANDIDATES)
        cost_table = await _find_table(db, _COMMON_COST_CANDIDATES)

        if sales_table:
            cols = await _get_columns(db, sales_table)
            # Look for margin-related columns
            margin_col = next((c for c in cols if "margen" in c.lower() or "margin" in c.lower()), None)
            price_col = next((c for c in cols if "precio" in c.lower() or "price" in c.lower()), None)
            cost_col = next((c for c in cols if "costo" in c.lower() or "cost" in c.lower()), None)
            date_col = next((c for c in cols if "fecha" in c.lower() or "date" in c.lower()), None)
            vendor_col = next((c for c in cols if "vendedor" in c.lower() or "vendor" in c.lower() or "seller" in c.lower()), None)

            if margin_col and date_col:
                # Vendors below margin floor
                q = f"""
                    SELECT
                        COALESCE("{vendor_col}"::text, 'Sin vendedor') as vendedor,
                        ROUND(AVG("{margin_col}"::numeric)*100,2) as margen_pct,
                        SUM(COALESCE("{price_col}"::numeric,0)) as venta_total,
                        MAX("{date_col}") as ultimo_dato
                    FROM torvalia."{sales_table}"
                    WHERE "{date_col}" >= NOW() - INTERVAL '90 days'
                    GROUP BY "{vendor_col}"
                    HAVING AVG("{margin_col}"::numeric)*100 < {pol.MARGIN_FLOOR_PCT}
                    ORDER BY venta_total DESC
                    LIMIT 10
                """ if vendor_col and price_col else f"""
                    SELECT
                        'Margen bajo detectado' as vendedor,
                        ROUND(AVG("{margin_col}"::numeric)*100,2) as margen_pct,
                        0 as venta_total,
                        MAX("{date_col}") as ultimo_dato
                    FROM torvalia."{sales_table}"
                    WHERE "{date_col}" >= NOW() - INTERVAL '90 days'
                    HAVING AVG("{margin_col}"::numeric)*100 < {pol.MARGIN_FLOOR_PCT}
                """
                try:
                    r = await db.execute(text(q))
                    for row in r.fetchall():
                        alerts.append({
                            "id": f"margin-{row[0]}",
                            "type": "margen_bajo",
                            "title": f"Margen bajo — {row[0]}",
                            "description": f"Margen promedio {row[1]}% < piso {pol.MARGIN_FLOOR_PCT}% (POL-FIN-004 §2.1)",
                            "impact_mxn": float(row[2] or 0),
                            "status": "nueva",
                            "responsible": str(row[0]),
                            "last_data": str(row[3]) if row[3] else None,
                            "policy_ref": "§2.1",
                        })
                except Exception:
                    pass

        if cost_table:
            cols = await _get_columns(db, cost_table)
            pct_col = next((c for c in cols if "pct" in c.lower() or "porcentaje" in c.lower() or "porciento" in c.lower()), None)
            prod_col = next((c for c in cols if "producto" in c.lower() or "product" in c.lower() or "sku" in c.lower()), None)
            date_col = next((c for c in cols if "fecha" in c.lower() or "date" in c.lower()), None)
            if pct_col and date_col:
                q = f"""
                    SELECT
                        COALESCE("{prod_col}"::text,'Sin producto') as producto,
                        "{pct_col}"::numeric as pct,
                        "{date_col}" as fecha
                    FROM torvalia."{cost_table}"
                    WHERE "{pct_col}"::numeric >= {pol.COST_INCREASE_THRESHOLD_PCT}
                    ORDER BY "{pct_col}"::numeric DESC
                    LIMIT 10
                """ if prod_col else f"""
                    SELECT 'Alza detectada', "{pct_col}"::numeric, "{date_col}"
                    FROM torvalia."{cost_table}"
                    WHERE "{pct_col}"::numeric >= {pol.COST_INCREASE_THRESHOLD_PCT}
                    ORDER BY "{pct_col}"::numeric DESC LIMIT 10
                """
                try:
                    r = await db.execute(text(q))
                    for row in r.fetchall():
                        severity = pol.get_severity(float(row[1]))
                        alerts.append({
                            "id": f"cost-{row[0]}",
                            "type": "alza_costo",
                            "title": f"Alza de costo — {row[0]}",
                            "description": f"Alza {row[1]}% > umbral {pol.COST_INCREASE_THRESHOLD_PCT}% (POL-FIN-004 §2.2). Severidad: {severity['label']}",
                            "impact_mxn": 0,
                            "status": "nueva",
                            "responsible": "sin_dato",
                            "last_data": str(row[2]) if row[2] else None,
                            "policy_ref": "§2.2",
                            "severity": severity["label"],
                            "severity_color": severity["color"],
                        })
                except Exception:
                    pass

        if not alerts:
            alerts.append({
                "id": "no-data",
                "type": "info",
                "title": "Sin alertas activas",
                "description": "No se encontraron tablas de ventas o costos reconocibles en la base de datos.",
                "impact_mxn": 0,
                "status": "sin_dato",
                "responsible": "sin_dato",
                "last_data": None,
                "policy_ref": None,
            })

        alerts.sort(key=lambda a: a["impact_mxn"], reverse=True)
        return {"alerts": alerts, "db_available": True}

    except Exception as e:
        return {"alerts": [], "error": str(e), "db_available": False}
