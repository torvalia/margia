"""
/api/chat — pregúntale a los datos: consultas en lenguaje natural.
Schema: torvalia. Muestra la query usada, tabla y gráfica sugerida.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from pydantic import BaseModel
import re

router = APIRouter(prefix="/api/chat", tags=["chat"])

SCHEMA = DB_SCHEMA

# Known queries by keyword
QUERY_MAP = {
    "margen por vendedor": {
        "sql": f"""SELECT e.full_name AS vendedor,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100 AS margen_pct,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost)) AS margen_mxn
        FROM {SCHEMA}.sales_order_lines sol
        JOIN {SCHEMA}.sales_orders so ON so.order_id=sol.order_id
        JOIN {SCHEMA}.employees e ON e.employee_id=so.sales_rep_id
        WHERE so.status!='cancelled'
        GROUP BY e.full_name ORDER BY margen_pct DESC""",
        "chart": "bar", "x": "vendedor", "y": "margen_pct", "label": "Margen % por vendedor",
    },
    "top producto": {
        "sql": f"""SELECT p.name AS producto, p.category,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost)) AS margen_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100 AS margen_pct
        FROM {SCHEMA}.sales_order_lines sol
        JOIN {SCHEMA}.products p ON p.product_id=sol.product_id
        JOIN {SCHEMA}.sales_orders so ON so.order_id=sol.order_id
        WHERE so.status!='cancelled'
        GROUP BY p.name, p.category ORDER BY venta_mxn DESC LIMIT 20""",
        "chart": "bar", "x": "producto", "y": "venta_mxn", "label": "Top productos por venta",
    },
    "descuento": {
        "sql": f"""SELECT e.full_name AS vendedor,
            AVG(sol.discount_pct) AS descuento_promedio,
            MAX(sol.discount_pct) AS descuento_maximo,
            COUNT(*) AS lineas
        FROM {SCHEMA}.sales_order_lines sol
        JOIN {SCHEMA}.sales_orders so ON so.order_id=sol.order_id
        JOIN {SCHEMA}.employees e ON e.employee_id=so.sales_rep_id
        WHERE so.status!='cancelled' AND sol.discount_pct > 0
        GROUP BY e.full_name ORDER BY descuento_promedio DESC""",
        "chart": "bar", "x": "vendedor", "y": "descuento_promedio", "label": "Descuento promedio por vendedor",
    },
    "cliente": {
        "sql": f"""SELECT c.name AS cliente, c.segment, c.city,
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100 AS margen_pct
        FROM {SCHEMA}.customers c
        JOIN {SCHEMA}.sales_orders so ON so.customer_id=c.customer_id
        JOIN {SCHEMA}.sales_order_lines sol ON sol.order_id=so.order_id
        WHERE so.status!='cancelled'
        GROUP BY c.name, c.segment, c.city ORDER BY venta_mxn DESC LIMIT 30""",
        "chart": "bar", "x": "cliente", "y": "venta_mxn", "label": "Venta por cliente",
    },
    "tendencia": {
        "sql": f"""SELECT DATE_TRUNC('month', so.order_date) AS mes,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100 AS margen_pct
        FROM {SCHEMA}.sales_orders so
        JOIN {SCHEMA}.sales_order_lines sol ON sol.order_id=so.order_id
        WHERE so.status!='cancelled'
        GROUP BY mes ORDER BY mes""",
        "chart": "line", "x": "mes", "y": "margen_pct", "label": "Tendencia de margen mensual",
    },
    "proveedor": {
        "sql": f"""SELECT s.name AS proveedor,
            COUNT(DISTINCT p.product_id) AS productos,
            AVG(p.list_price-p.standard_cost)/NULLIF(AVG(p.list_price),0)*100 AS margen_catalogo_pct,
            SUM(sol.qty*sol.unit_price) AS venta_mxn
        FROM {SCHEMA}.suppliers s
        JOIN {SCHEMA}.products p ON p.supplier_id=s.supplier_id
        LEFT JOIN {SCHEMA}.sales_order_lines sol ON sol.product_id=p.product_id
        LEFT JOIN {SCHEMA}.sales_orders so ON so.order_id=sol.order_id AND so.status!='cancelled'
        GROUP BY s.name ORDER BY venta_mxn DESC NULLS LAST""",
        "chart": "bar", "x": "proveedor", "y": "margen_catalogo_pct", "label": "Margen catálogo por proveedor",
    },
    "sucursal": {
        "sql": f"""SELECT w.name AS sucursal, w.city,
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100 AS margen_pct
        FROM {SCHEMA}.warehouses w
        JOIN {SCHEMA}.sales_orders so ON so.warehouse_id=w.warehouse_id
        JOIN {SCHEMA}.sales_order_lines sol ON sol.order_id=so.order_id
        WHERE so.status!='cancelled'
        GROUP BY w.name, w.city ORDER BY venta_mxn DESC""",
        "chart": "bar", "x": "sucursal", "y": "venta_mxn", "label": "Venta por sucursal",
    },
}


class ChatRequest(BaseModel):
    pregunta: str


@router.post("")
async def chat_query(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "respuesta": "DATABASE_URL no configurado"}

    pregunta = req.pregunta.lower()

    # Find best matching query
    matched_key = None
    for key in QUERY_MAP:
        keywords = key.split()
        if any(kw in pregunta for kw in keywords):
            matched_key = key
            break

    if not matched_key:
        # Fallback: try to build a simple query
        return {
            "respuesta": "No encontré una consulta específica para esa pregunta. Intenta con: margen por vendedor, top productos, descuentos, clientes, tendencia mensual, proveedores, o sucursales.",
            "sugerencias": list(QUERY_MAP.keys()),
            "tabla": [],
            "query_usada": None,
            "chart": None,
        }

    qinfo = QUERY_MAP[matched_key]
    try:
        r = await db.execute(text(qinfo["sql"]))
        rows = [dict(row) for row in r.mappings().all()]
        # Serialize decimals
        for row in rows:
            for k, v in row.items():
                if hasattr(v, '__float__'):
                    row[k] = round(float(v), 2)
                elif hasattr(v, 'isoformat'):
                    row[k] = str(v)[:10]

        return {
            "respuesta": f"Encontré {len(rows)} registros para '{matched_key}'.",
            "tabla": rows,
            "query_usada": qinfo["sql"],
            "chart": {"tipo": qinfo["chart"], "x": qinfo["x"], "y": qinfo["y"], "label": qinfo["label"]},
            "fuente": f"schema: {SCHEMA}",
        }
    except Exception as e:
        return {"error": str(e), "respuesta": f"Error al ejecutar la consulta: {e}", "tabla": [], "query_usada": qinfo["sql"]}
