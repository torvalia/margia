"""
/api/alerts — bandeja de alertas ordenadas por impacto financiero.
Schema: torvalia. Usa los mismos campos que el frontend espera:
  id, title, description, status, severity, severity_color,
  responsible, impact_mxn, last_data, policy_ref, type
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

SEVERITY_COLORS = {
    "alta": "#dc2626",
    "media": "#ea580c",
    "baja": "#d97706",
}


@router.get("")
async def get_alerts(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"alerts": [], "error": "sin_dato", "message": "DATABASE_URL no configurado", "db_available": False}

    alerts = []

    # 1. Descuentos sobre límite sin aprobación
    try:
        r = await db.execute(text(f"""
            SELECT
                sol.order_id,
                sol.discount_pct,
                sol.qty * (sol.list_price - sol.unit_price) AS impacto_mxn,
                so.order_date,
                e.full_name AS vendedor,
                c.name AS cliente
            FROM {DB_SCHEMA}.sales_order_lines sol
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            JOIN {DB_SCHEMA}.customers c ON c.customer_id = so.customer_id
            JOIN {DB_SCHEMA}.employees e ON e.employee_id = so.sales_rep_id
            LEFT JOIN {DB_SCHEMA}.discount_approvals da ON da.order_id = sol.order_id
                AND da.decision = 'approved' AND da.max_discount_pct >= sol.discount_pct
            WHERE sol.discount_pct > 10 AND da.approval_id IS NULL
              AND so.status != 'cancelled'
            ORDER BY impacto_mxn DESC
            LIMIT 10
        """))
        rows = r.mappings().all()
        for row in rows:
            disc = float(row["discount_pct"] or 0)
            alerts.append({
                "id": f"desc-{row['order_id']}",
                "type": "descuento_sin_aprobacion",
                "title": f"Descuento {disc:.1f}% sin aprobación",
                "description": f"Pedido #{row['order_id']} — {row['cliente']} (vendedor: {row['vendedor']})",
                "impact_mxn": float(row["impacto_mxn"] or 0),
                "last_data": str(row["order_date"]) if row["order_date"] else None,
                "status": "nueva",
                "responsible": row["vendedor"],
                "severity": "alta" if disc > 20 else "media",
                "severity_color": SEVERITY_COLORS["alta"] if disc > 20 else SEVERITY_COLORS["media"],
                "policy_ref": "§2.2 POL-FIN-004 v3.2",
            })
    except Exception as e:
        alerts.append({
            "id": "error-desc", "type": "error", "title": "Error — descuentos",
            "description": str(e), "impact_mxn": 0, "status": "nueva",
            "severity": "baja", "severity_color": SEVERITY_COLORS["baja"],
        })

    # 2. Productos con margen crítico (alza de costo no trasladada)
    try:
        r = await db.execute(text(f"""
            WITH latest_cost AS (
                SELECT DISTINCT ON (product_id) product_id, unit_cost, effective_date
                FROM {DB_SCHEMA}.product_cost_history
                ORDER BY product_id, effective_date DESC
            ),
            recent_sales AS (
                SELECT sol.product_id, SUM(sol.qty * sol.unit_price) AS venta_reciente
                FROM {DB_SCHEMA}.sales_order_lines sol
                JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
                WHERE so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '90 days'
                GROUP BY sol.product_id
            )
            SELECT
                p.product_id, p.name AS producto, p.list_price, lc.unit_cost,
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
            mp = float(row["margen_pct"] or 0)
            alerts.append({
                "id": f"costo-{row['product_id']}",
                "type": "alza_costo",
                "title": f"Margen crítico: {mp:.1f}%",
                "description": f"{row['producto']} — costo {float(row['unit_cost']):.2f} vs precio {float(row['list_price']):.2f} MXN",
                "impact_mxn": float(row["venta_reciente"] or 0) * 0.05,
                "last_data": str(row["effective_date"]) if row["effective_date"] else None,
                "status": "nueva",
                "responsible": "Gerente Comercial",
                "severity": "alta" if mp < 5 else "media",
                "severity_color": SEVERITY_COLORS["alta"] if mp < 5 else SEVERITY_COLORS["media"],
                "policy_ref": "§2.3 POL-FIN-004 v3.2",
            })
    except Exception as e:
        alerts.append({
            "id": "error-costo", "type": "error", "title": "Error — alzas de costo",
            "description": str(e), "impact_mxn": 0, "status": "nueva",
            "severity": "baja", "severity_color": SEVERITY_COLORS["baja"],
        })

    # 3. Vendedores con caída de margen
    try:
        r = await db.execute(text(f"""
            WITH ventas AS (
                SELECT
                    so.sales_rep_id,
                    e.full_name,
                    SUM(CASE WHEN so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '60 days'
                             THEN sol.qty * (sol.unit_price - sol.unit_cost) END) AS margen_rec,
                    SUM(CASE WHEN so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '60 days'
                             THEN sol.qty * sol.unit_price END) AS venta_rec,
                    SUM(CASE WHEN so.order_date BETWEEN
                                (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '120 days'
                                AND (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '61 days'
                             THEN sol.qty * (sol.unit_price - sol.unit_cost) END) AS margen_ant,
                    SUM(CASE WHEN so.order_date BETWEEN
                                (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '120 days'
                                AND (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders) - INTERVAL '61 days'
                             THEN sol.qty * sol.unit_price END) AS venta_ant
                FROM {DB_SCHEMA}.sales_orders so
                JOIN {DB_SCHEMA}.sales_order_lines sol ON sol.order_id = so.order_id
                JOIN {DB_SCHEMA}.employees e ON e.employee_id = so.sales_rep_id
                WHERE so.status != 'cancelled'
                GROUP BY so.sales_rep_id, e.full_name
            )
            SELECT full_name,
                margen_rec / NULLIF(venta_rec, 0) * 100 AS margen_pct_rec,
                margen_ant / NULLIF(venta_ant, 0) * 100 AS margen_pct_ant,
                margen_rec - margen_ant AS delta_margen
            FROM ventas
            WHERE margen_rec < margen_ant AND venta_rec > 0 AND venta_ant > 0
            ORDER BY delta_margen ASC
            LIMIT 5
        """))
        rows = r.mappings().all()
        for row in rows:
            delta = float(row["delta_margen"] or 0)
            alerts.append({
                "id": f"vendedor-{row['full_name'].replace(' ', '-')}",
                "type": "vendedor_a_la_baja",
                "title": f"Caída de margen: {row['full_name']}",
                "description": f"Margen bajó de {float(row['margen_pct_ant'] or 0):.1f}% a {float(row['margen_pct_rec'] or 0):.1f}% (últimos 60 días vs 60 anteriores)",
                "impact_mxn": abs(delta),
                "last_data": None,
                "status": "nueva",
                "responsible": row["full_name"],
                "severity": "alta" if abs(delta) > 50000 else "media",
                "severity_color": SEVERITY_COLORS["alta"] if abs(delta) > 50000 else SEVERITY_COLORS["media"],
                "policy_ref": "§2.1 POL-FIN-004 v3.2",
            })
    except Exception as e:
        alerts.append({
            "id": "error-vend", "type": "error", "title": "Error — vendedores",
            "description": str(e), "impact_mxn": 0, "status": "nueva",
            "severity": "baja", "severity_color": SEVERITY_COLORS["baja"],
        })

    alerts.sort(key=lambda x: x.get("impact_mxn", 0), reverse=True)

    try:
        r = await db.execute(text(f"SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders"))
        last_date = str(r.scalar())[:10]
    except Exception:
        last_date = None

    return {
        "alerts": alerts,
        "last_data_date": last_date,
        "total": len(alerts),
        "db_available": True,
    }
