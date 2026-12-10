"""
/api/alerts — priority alert tray ordered by financial impact.
discount_pct is stored as 0-100 scale (e.g. 6.00 = 6%).
Cost increases detected via LAG() over product_cost_history entries.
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

    # 1. Cost increases detected via LAG() — compares consecutive cost entries per product
    try:
        r = await db.execute(text("""
            WITH ranked AS (
                SELECT product_id, unit_cost, effective_date,
                       LAG(unit_cost) OVER (PARTITION BY product_id ORDER BY effective_date) as prev_cost,
                       LAG(effective_date) OVER (PARTITION BY product_id ORDER BY effective_date) as prev_date
                FROM torvalia.product_cost_history
            ),
            increases AS (
                SELECT r.product_id, r.prev_cost, r.unit_cost as new_cost, r.effective_date,
                       ROUND((r.unit_cost - r.prev_cost)/NULLIF(r.prev_cost,0)*100,2) as pct_increase
                FROM ranked r
                WHERE r.prev_cost IS NOT NULL AND r.unit_cost > r.prev_cost * 1.03
            )
            SELECT p.name, i.prev_cost, i.new_cost, i.effective_date, i.pct_increase,
                   s.name as supplier,
                   COALESCE(
                     ROUND(SUM(sol.qty * (i.new_cost - sol.unit_cost)) FILTER (WHERE sol.unit_cost BETWEEN i.prev_cost AND i.new_cost),2),
                     0
                   ) as absorbed_mxn,
                   CURRENT_DATE - i.effective_date as days_since
            FROM increases i
            JOIN torvalia.products p ON p.product_id = i.product_id
            LEFT JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id
            LEFT JOIN torvalia.sales_order_lines sol ON sol.product_id = i.product_id
            GROUP BY p.name, i.prev_cost, i.new_cost, i.effective_date, i.pct_increase, s.name
            ORDER BY absorbed_mxn DESC NULLS LAST
            LIMIT 10
        """))
        for row in r.fetchall():
            impact = float(row[6]) if row[6] else 0
            pct = float(row[4]) if row[4] else 0
            days = int(row[7]) if row[7] is not None else 0
            alerts.append({
                "id": f"cost_{str(row[0])[:20].replace(' ','_')}",
                "type": "alza_costo",
                "title": f"Alza de costo no trasladada: {row[0]}",
                "description": f"Proveedor {row[5] or 'desconocido'}: costo subió {pct}% el {row[3]} (${row[1]}→${row[2]} MXN). {days} días sin trasladar.",
                "impact_mxn": impact,
                "severity": "alta" if pct > 10 else "media" if pct > 5 else "baja",
                "severity_color": "#ef4444" if pct > 10 else "#f97316" if pct > 5 else "#eab308",
                "status": "nueva",
                "responsible": "Gerente Comercial",
                "source": "torvalia.product_cost_history (LAG) + products + suppliers",
                "date": str(row[3]) if row[3] else None,
            })
    except Exception as e:
        alerts.append({"id": "err_cost", "type": "error", "title": "Error en alzas de costo",
                       "description": str(e), "impact_mxn": 0, "severity": "baja",
                       "severity_color": "#6b7280", "status": "error"})

    # 2. Discounts exceeding policy (>15 requires approval per POL-FIN-004 §2.2)
    # discount_pct stored as 0-100 scale
    try:
        r = await db.execute(text("""
            SELECT
                e.full_name as vendedor,
                COUNT(*) as lineas_exceso,
                ROUND(AVG(sol.discount_pct), 2) as desc_prom_pct,
                ROUND(SUM(sol.list_price * sol.qty * sol.discount_pct / 100.0), 2) as impacto_mxn,
                MAX(so.order_date) as ultimo_pedido
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
            LEFT JOIN torvalia.discount_approvals da ON da.order_id = sol.order_id
            WHERE sol.discount_pct > 15
              AND da.approval_id IS NULL
            GROUP BY e.full_name
            HAVING COUNT(*) > 2
            ORDER BY impacto_mxn DESC NULLS LAST
            LIMIT 10
        """))
        for row in r.fetchall():
            impact = float(row[3]) if row[3] else 0
            alerts.append({
                "id": f"disc_{str(row[0])[:20].replace(' ','_')}",
                "type": "descuento_sin_aprobacion",
                "title": f"Descuentos sin aprobación: {row[0]}",
                "description": f"{row[1]} líneas con descuento promedio {row[2]}% sobre el límite del 15% (§2.2 POL-FIN-004). Impacto: ${impact:,.0f} MXN",
                "impact_mxn": impact,
                "severity": "alta" if impact > 500000 else "media" if impact > 100000 else "baja",
                "severity_color": "#ef4444" if impact > 500000 else "#f97316" if impact > 100000 else "#eab308",
                "status": "nueva",
                "responsible": row[0],
                "source": "torvalia.sales_order_lines + discount_approvals (discount_pct scale 0-100)",
                "date": str(row[4]) if row[4] else None,
            })
    except Exception as e:
        alerts.append({"id": "err_disc", "type": "error", "title": "Error en descuentos",
                       "description": str(e), "impact_mxn": 0, "severity": "baja",
                       "severity_color": "#6b7280", "status": "error"})

    # 3. Vendors with declining margin (last 3 months vs previous 3)
    try:
        r = await db.execute(text("""
            WITH last_date AS (SELECT MAX(order_date) as d FROM torvalia.sales_orders),
            recent AS (
                SELECT e.full_name as vendedor,
                    ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_reciente
                FROM torvalia.sales_order_lines sol
                JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
                JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
                CROSS JOIN last_date
                WHERE so.order_date >= last_date.d - INTERVAL '3 months'
                GROUP BY e.full_name
            ),
            prev AS (
                SELECT e.full_name as vendedor,
                    ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_prev
                FROM torvalia.sales_order_lines sol
                JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
                JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
                CROSS JOIN last_date
                WHERE so.order_date >= last_date.d - INTERVAL '6 months'
                  AND so.order_date < last_date.d - INTERVAL '3 months'
                GROUP BY e.full_name
            )
            SELECT r.vendedor, r.margen_reciente, p.margen_prev,
                ROUND(r.margen_reciente - p.margen_prev, 2) as variacion
            FROM recent r JOIN prev p ON p.vendedor = r.vendedor
            WHERE r.margen_reciente < p.margen_prev - 2
            ORDER BY variacion ASC LIMIT 5
        """))
        for row in r.fetchall():
            variacion = float(row[3]) if row[3] else 0
            alerts.append({
                "id": f"marg_{str(row[0])[:20].replace(' ','_')}",
                "type": "margen_a_la_baja",
                "title": f"Margen a la baja: {row[0]}",
                "description": f"Margen bajó {abs(variacion):.1f}pp en últimos 3 meses ({row[2]}% → {row[1]}%)",
                "impact_mxn": abs(variacion) * 10000,
                "severity": "media",
                "severity_color": "#f97316",
                "status": "nueva",
                "responsible": row[0],
                "source": "torvalia.sales_order_lines + sales_orders (ventana: último dato)",
                "date": str(date.today()),
            })
    except Exception:
        pass

    alerts.sort(key=lambda x: x.get("impact_mxn", 0), reverse=True)

    try:
        r2 = await db.execute(text("SELECT MAX(order_date) FROM torvalia.sales_orders"))
        last_date = r2.scalar()
    except Exception:
        last_date = None

    return {
        "today": str(date.today()),
        "last_data_date": str(last_date) if last_date else None,
        "total": len(alerts),
        "alerts": alerts,
    }
