"""
/api/alerts — priority alert tray ordered by financial impact.
Uses real TORVALIA schema with direct queries.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from datetime import date

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("")
async def get_alerts(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_base", "alerts": []}

    alerts = []

    try:
        # 1. Cost increases not passed to price (product_cost_history vs products.standard_cost)
        r = await db.execute(text("""
            SELECT
                p.name as product_name,
                p.standard_cost as current_std_cost,
                pch.unit_cost as new_cost,
                pch.effective_date,
                ROUND((pch.unit_cost - p.standard_cost) / NULLIF(p.standard_cost, 0) * 100, 2) as pct_increase,
                ROUND(
                    SUM(sol.qty * (pch.unit_cost - sol.unit_cost)) FILTER (WHERE sol.unit_cost < pch.unit_cost),
                    2
                ) as estimated_absorbed_mxn
            FROM torvalia.product_cost_history pch
            JOIN torvalia.products p ON p.product_id = pch.product_id
            LEFT JOIN torvalia.sales_order_lines sol ON sol.product_id = pch.product_id
            WHERE pch.unit_cost > p.standard_cost * 1.03
            GROUP BY p.name, p.standard_cost, pch.unit_cost, pch.effective_date
            ORDER BY estimated_absorbed_mxn DESC NULLS LAST
            LIMIT 10
        """))
        for row in r.fetchall():
            impact = float(row[5]) if row[5] else 0
            alerts.append({
                "id": f"cost_{row[0][:20].replace(' ','_')}",
                "type": "alza_costo",
                "title": f"Alza de costo no trasladada: {row[0]}",
                "description": f"Costo subió {row[4]}% el {row[3]}. Costo absorbido estimado: ${impact:,.0f} MXN",
                "impact_mxn": impact,
                "severity": "alta" if impact > 100000 else "media" if impact > 20000 else "baja",
                "severity_color": "#ef4444" if impact > 100000 else "#f97316" if impact > 20000 else "#eab308",
                "status": "nueva",
                "responsible": "Gerente Comercial",
                "source": "torvalia.product_cost_history + products + sales_order_lines",
                "date": str(row[3]) if row[3] else None,
            })
    except Exception as e:
        alerts.append({"id": "err_cost", "type": "error", "title": "Error en alzas de costo", "description": str(e), "impact_mxn": 0, "severity": "baja", "severity_color": "#6b7280", "status": "error"})

    try:
        # 2. Discounts exceeding policy levels (>15% requires approval per POL-FIN-004 §2.2)
        r = await db.execute(text("""
            SELECT
                e.full_name as vendedor,
                COUNT(*) as lineas_exceso,
                ROUND(AVG(sol.discount_pct) * 100, 2) as desc_prom_pct,
                ROUND(SUM(sol.list_price * sol.qty * sol.discount_pct), 2) as impacto_mxn,
                MAX(so.order_date) as ultimo_pedido
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
            LEFT JOIN torvalia.discount_approvals da ON da.order_id = sol.order_id
            WHERE sol.discount_pct > 0.15
              AND da.approval_id IS NULL
            GROUP BY e.full_name
            HAVING COUNT(*) > 2
            ORDER BY impacto_mxn DESC NULLS LAST
            LIMIT 10
        """))
        for row in r.fetchall():
            impact = float(row[3]) if row[3] else 0
            alerts.append({
                "id": f"disc_{row[0][:20].replace(' ','_')}",
                "type": "descuento_sin_aprobacion",
                "title": f"Descuentos sin aprobación: {row[0]}",
                "description": f"{row[1]} líneas con descuento promedio {row[2]}% sobre el límite del 15% (§2.2 POL-FIN-004). Impacto: ${impact:,.0f} MXN",
                "impact_mxn": impact,
                "severity": "alta" if impact > 50000 else "media" if impact > 10000 else "baja",
                "severity_color": "#ef4444" if impact > 50000 else "#f97316" if impact > 10000 else "#eab308",
                "status": "nueva",
                "responsible": row[0],
                "source": "torvalia.sales_order_lines + discount_approvals",
                "date": str(row[4]) if row[4] else None,
            })
    except Exception as e:
        alerts.append({"id": "err_disc", "type": "error", "title": "Error en descuentos", "description": str(e), "impact_mxn": 0, "severity": "baja", "severity_color": "#6b7280", "status": "error"})

    try:
        # 3. Vendors with declining margin (last 3 months vs previous 3)
        r = await db.execute(text("""
            WITH recent AS (
                SELECT e.full_name as vendedor,
                    ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_reciente
                FROM torvalia.sales_order_lines sol
                JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
                JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
                WHERE so.order_date >= (SELECT MAX(order_date) - INTERVAL '3 months' FROM torvalia.sales_orders)
                GROUP BY e.full_name
            ),
            prev AS (
                SELECT e.full_name as vendedor,
                    ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_prev
                FROM torvalia.sales_order_lines sol
                JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
                JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
                WHERE so.order_date >= (SELECT MAX(order_date) - INTERVAL '6 months' FROM torvalia.sales_orders)
                  AND so.order_date < (SELECT MAX(order_date) - INTERVAL '3 months' FROM torvalia.sales_orders)
                GROUP BY e.full_name
            )
            SELECT r.vendedor, r.margen_reciente, p.margen_prev,
                ROUND(r.margen_reciente - p.margen_prev, 2) as variacion
            FROM recent r JOIN prev p ON p.vendedor = r.vendedor
            WHERE r.margen_reciente < p.margen_prev - 2
            ORDER BY variacion ASC
            LIMIT 5
        """))
        for row in r.fetchall():
            variacion = float(row[3]) if row[3] else 0
            alerts.append({
                "id": f"marg_{row[0][:20].replace(' ','_')}",
                "type": "margen_a_la_baja",
                "title": f"Margen a la baja: {row[0]}",
                "description": f"Margen bajó {abs(variacion):.1f}pp en los últimos 3 meses ({row[2]}% → {row[1]}%)",
                "impact_mxn": abs(variacion) * 10000,
                "severity": "media",
                "severity_color": "#f97316",
                "status": "nueva",
                "responsible": row[0],
                "source": "torvalia.sales_order_lines + sales_orders + employees",
                "date": str(date.today()),
            })
    except Exception as e:
        pass

    # Sort by impact descending
    alerts.sort(key=lambda x: x.get("impact_mxn", 0), reverse=True)

    # Add today and last data date
    try:
        r2 = await db.execute(text("SELECT MAX(order_date) FROM torvalia.sales_orders"))
        last_date = r2.scalar()
    except:
        last_date = None

    return {
        "today": str(date.today()),
        "last_data_date": str(last_date) if last_date else None,
        "total": len(alerts),
        "alerts": alerts,
        "disclaimer": "Datos ficticios para demostración. Las proyecciones son estimaciones, no garantías.",
    }
