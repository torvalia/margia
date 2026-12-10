"""
/api/alerts — bandeja de alertas ordenadas por impacto financiero.
Schema: torvalia
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("")
async def get_alerts(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"alerts": [], "error": "sin_dato", "message": "DATABASE_URL no configurado"}

    alerts = []

    try:
        # 1. Descuentos sobre límite (>30%) sin aprobación
        r = await db.execute(text(f"""
            SELECT
                sol.order_id,
                sol.discount_pct,
                sol.qty * sol.unit_price AS venta_neta,
                sol.qty * (sol.list_price - sol.unit_price) AS impacto_descuento,
                so.order_date,
                e.full_name AS vendedor,
                c.name AS cliente
            FROM {DB_SCHEMA}.sales_order_lines sol
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            JOIN {DB_SCHEMA}.customers c ON c.customer_id = so.customer_id
            JOIN {DB_SCHEMA}.employees e ON e.employee_id = so.sales_rep_id
            LEFT JOIN {DB_SCHEMA}.discount_approvals da ON da.order_id = sol.order_id AND da.decision = 'approved'
            WHERE sol.discount_pct > 30 AND da.approval_id IS NULL
            ORDER BY impacto_descuento DESC
            LIMIT 10
        """))
        rows = r.mappings().all()
        for row in rows:
            alerts.append({
                "id": f"desc-{row['order_id']}",
                "tipo": "descuento_sin_aprobacion",
                "titulo": f"Descuento {float(row['discount_pct']):.1f}% sin aprobación",
                "descripcion": f"Pedido #{row['order_id']} — {row['cliente']} (vendedor: {row['vendedor']})",
                "impacto_mxn": float(row['impacto_descuento'] or 0),
                "fecha": str(row['order_date']),
                "estado": "nueva",
                "responsable": row['vendedor'],
                "severidad": "alta" if float(row['discount_pct']) > 40 else "media",
            })
    except Exception as e:
        alerts.append({"tipo": "error", "titulo": "Error en descuentos", "descripcion": str(e), "impacto_mxn": 0})

    try:
        # 2. Alzas de costo recientes no trasladadas
        r = await db.execute(text(f"""
            WITH latest_cost AS (
                SELECT DISTINCT ON (product_id)
                    product_id, unit_cost, effective_date
                FROM {DB_SCHEMA}.product_cost_history
                ORDER BY product_id, effective_date DESC
            ),
            prev_cost AS (
                SELECT DISTINCT ON (product_id)
                    product_id, unit_cost AS prev_cost
                FROM {DB_SCHEMA}.product_cost_history
                ORDER BY product_id, effective_date DESC
                OFFSET 1
            ),
            recent_sales AS (
                SELECT
                    sol.product_id,
                    SUM(sol.qty * sol.unit_price) AS venta_reciente
                FROM {DB_SCHEMA}.sales_order_lines sol
                JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
                WHERE so.order_date >= CURRENT_DATE - INTERVAL '90 days'
                GROUP BY sol.product_id
            )
            SELECT
                p.product_id,
                p.name AS producto,
                p.list_price,
                lc.unit_cost AS costo_actual,
                lc.effective_date,
                COALESCE(rs.venta_reciente, 0) AS venta_reciente,
                (p.list_price - lc.unit_cost) / NULLIF(p.list_price, 0) * 100 AS margen_pct
            FROM {DB_SCHEMA}.products p
            JOIN latest_cost lc ON lc.product_id = p.product_id
            LEFT JOIN recent_sales rs ON rs.product_id = p.product_id
            WHERE (p.list_price - lc.unit_cost) / NULLIF(p.list_price, 0) < 0.15
              AND COALESCE(rs.venta_reciente, 0) > 0
            ORDER BY venta_reciente DESC
            LIMIT 8
        """))
        rows = r.mappings().all()
        for row in rows:
            alerts.append({
                "id": f"costo-{row['product_id']}",
                "tipo": "alza_costo",
                "titulo": f"Margen crítico: {float(row['margen_pct'] or 0):.1f}%",
                "descripcion": f"{row['producto']} — costo {float(row['costo_actual']):.2f} vs precio {float(row['list_price']):.2f} MXN",
                "impacto_mxn": float(row['venta_reciente'] or 0) * 0.05,
                "fecha": str(row['effective_date']),
                "estado": "nueva",
                "responsable": "Gerente Comercial",
                "severidad": "alta" if float(row['margen_pct'] or 0) < 5 else "media",
            })
    except Exception as e:
        alerts.append({"tipo": "error", "titulo": "Error en alzas de costo", "descripcion": str(e), "impacto_mxn": 0})

    try:
        # 3. Vendedores con caída de margen (últimos 60 vs 60 anteriores)
        r = await db.execute(text(f"""
            WITH ventas AS (
                SELECT
                    so.sales_rep_id,
                    e.full_name,
                    SUM(CASE WHEN so.order_date >= CURRENT_DATE - INTERVAL '60 days'
                             THEN sol.qty * (sol.unit_price - sol.unit_cost) END) AS margen_reciente,
                    SUM(CASE WHEN so.order_date >= CURRENT_DATE - INTERVAL '60 days'
                             THEN sol.qty * sol.unit_price END) AS venta_reciente,
                    SUM(CASE WHEN so.order_date BETWEEN CURRENT_DATE - INTERVAL '120 days'
                                                    AND CURRENT_DATE - INTERVAL '61 days'
                             THEN sol.qty * (sol.unit_price - sol.unit_cost) END) AS margen_anterior,
                    SUM(CASE WHEN so.order_date BETWEEN CURRENT_DATE - INTERVAL '120 days'
                                                    AND CURRENT_DATE - INTERVAL '61 days'
                             THEN sol.qty * sol.unit_price END) AS venta_anterior
                FROM {DB_SCHEMA}.sales_orders so
                JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
                JOIN {DB_SCHEMA}.employees e ON e.employee_id = so.sales_rep_id
                GROUP BY so.sales_rep_id, e.full_name
            )
            SELECT
                full_name,
                margen_reciente / NULLIF(venta_reciente, 0) * 100 AS margen_pct_rec,
                margen_anterior / NULLIF(venta_anterior, 0) * 100 AS margen_pct_ant,
                margen_reciente - margen_anterior AS delta_margen
            FROM ventas
            WHERE margen_reciente < margen_anterior
              AND venta_reciente > 0 AND venta_anterior > 0
            ORDER BY delta_margen ASC
            LIMIT 5
        """))
        rows = r.mappings().all()
        for row in rows:
            delta = float(row['delta_margen'] or 0)
            alerts.append({
                "id": f"vendedor-{row['full_name'].replace(' ','-')}",
                "tipo": "vendedor_a_la_baja",
                "titulo": f"Caída de margen: {row['full_name']}",
                "descripcion": f"Margen bajó de {float(row['margen_pct_ant'] or 0):.1f}% a {float(row['margen_pct_rec'] or 0):.1f}% (últimos 60 días)",
                "impacto_mxn": abs(delta),
                "fecha": None,
                "estado": "nueva",
                "responsable": row['full_name'],
                "severidad": "alta" if abs(delta) > 50000 else "media",
            })
    except Exception as e:
        alerts.append({"tipo": "error", "titulo": "Error en vendedores", "descripcion": str(e), "impacto_mxn": 0})

    # Ordenar por impacto financiero descendente
    alerts.sort(key=lambda x: x.get("impacto_mxn", 0), reverse=True)

    # Fecha del último dato
    try:
        r = await db.execute(text(f"SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders"))
        last_date = str(r.scalar())[:10]
    except Exception:
        last_date = None

    return {"alerts": alerts, "last_data_date": last_date, "total": len(alerts)}
