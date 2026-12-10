"""
/api/chat — pregúntale a los datos: consultas en lenguaje natural.
Schema: torvalia. POST /api/chat  body: { pregunta: string }
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from pydantic import BaseModel
from typing import Optional
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/chat", tags=["chat"])

S = DB_SCHEMA
_saved_reports: list[dict] = []

QUERY_MAP = {
    "margen por vendedor": {
        "sql": f"""SELECT e.full_name AS vendedor,
            ROUND(SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100,2) AS margen_pct,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost)) AS margen_mxn
        FROM {S}.sales_order_lines sol
        JOIN {S}.sales_orders so ON so.order_id=sol.order_id
        JOIN {S}.employees e ON e.employee_id=so.sales_rep_id
        WHERE so.status!='cancelled'
        GROUP BY e.full_name ORDER BY margen_mxn DESC""",
        "chart": "bar", "x": "vendedor", "y": "margen_pct", "label": "Margen % por vendedor",
    },
    "top producto": {
        "sql": f"""SELECT p.name AS producto, p.category,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            SUM(sol.qty*(sol.unit_price-sol.unit_cost)) AS margen_mxn,
            ROUND(SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100,2) AS margen_pct
        FROM {S}.sales_order_lines sol
        JOIN {S}.products p ON p.product_id=sol.product_id
        JOIN {S}.sales_orders so ON so.order_id=sol.order_id
        WHERE so.status!='cancelled'
        GROUP BY p.name, p.category ORDER BY venta_mxn DESC LIMIT 20""",
        "chart": "bar", "x": "producto", "y": "venta_mxn", "label": "Top productos por venta",
    },
    "descuento": {
        "sql": f"""SELECT e.full_name AS vendedor,
            ROUND(AVG(sol.discount_pct),2) AS descuento_promedio,
            MAX(sol.discount_pct) AS descuento_maximo,
            COUNT(*) AS lineas
        FROM {S}.sales_order_lines sol
        JOIN {S}.sales_orders so ON so.order_id=sol.order_id
        JOIN {S}.employees e ON e.employee_id=so.sales_rep_id
        WHERE so.status!='cancelled' AND sol.discount_pct > 0
        GROUP BY e.full_name ORDER BY descuento_promedio DESC""",
        "chart": "bar", "x": "vendedor", "y": "descuento_promedio", "label": "Descuento promedio por vendedor",
    },
    "cliente": {
        "sql": f"""SELECT c.name AS cliente, c.segment, c.city,
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            ROUND(SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100,2) AS margen_pct
        FROM {S}.customers c
        JOIN {S}.sales_orders so ON so.customer_id=c.customer_id
        JOIN {S}.sales_order_lines sol ON sol.order_id=so.order_id
        WHERE so.status!='cancelled'
        GROUP BY c.name, c.segment, c.city ORDER BY venta_mxn DESC LIMIT 30""",
        "chart": "bar", "x": "cliente", "y": "venta_mxn", "label": "Venta por cliente",
    },
    "tendencia": {
        "sql": f"""SELECT TO_CHAR(DATE_TRUNC('month', so.order_date),'YYYY-MM') AS mes,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            ROUND(SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100,2) AS margen_pct
        FROM {S}.sales_orders so
        JOIN {S}.sales_order_lines sol ON sol.order_id=so.order_id
        WHERE so.status!='cancelled'
        GROUP BY mes ORDER BY mes""",
        "chart": "line", "x": "mes", "y": "margen_pct", "label": "Tendencia de margen mensual",
    },
    "proveedor": {
        "sql": f"""SELECT s.name AS proveedor,
            COUNT(DISTINCT p.product_id) AS productos,
            ROUND(AVG(p.list_price-p.standard_cost)/NULLIF(AVG(p.list_price),0)*100,2) AS margen_catalogo_pct,
            COALESCE(SUM(sol.qty*sol.unit_price),0) AS venta_mxn
        FROM {S}.suppliers s
        JOIN {S}.products p ON p.supplier_id=s.supplier_id
        LEFT JOIN {S}.sales_order_lines sol ON sol.product_id=p.product_id
        LEFT JOIN {S}.sales_orders so ON so.order_id=sol.order_id AND so.status!='cancelled'
        GROUP BY s.name ORDER BY venta_mxn DESC NULLS LAST""",
        "chart": "bar", "x": "proveedor", "y": "margen_catalogo_pct", "label": "Margen catálogo por proveedor",
    },
    "sucursal": {
        "sql": f"""SELECT w.name AS sucursal, w.city,
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            ROUND(SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100,2) AS margen_pct
        FROM {S}.warehouses w
        JOIN {S}.sales_orders so ON so.warehouse_id=w.warehouse_id
        JOIN {S}.sales_order_lines sol ON sol.order_id=so.order_id
        WHERE so.status!='cancelled'
        GROUP BY w.name, w.city ORDER BY venta_mxn DESC""",
        "chart": "bar", "x": "sucursal", "y": "venta_mxn", "label": "Venta por sucursal",
    },
    "categoria": {
        "sql": f"""SELECT p.category AS categoria,
            SUM(sol.qty*sol.unit_price) AS venta_mxn,
            ROUND(SUM(sol.qty*(sol.unit_price-sol.unit_cost))/NULLIF(SUM(sol.qty*sol.unit_price),0)*100,2) AS margen_pct,
            COUNT(DISTINCT p.product_id) AS productos
        FROM {S}.products p
        JOIN {S}.sales_order_lines sol ON sol.product_id=p.product_id
        JOIN {S}.sales_orders so ON so.order_id=sol.order_id
        WHERE so.status!='cancelled'
        GROUP BY p.category ORDER BY venta_mxn DESC""",
        "chart": "bar", "x": "categoria", "y": "margen_pct", "label": "Margen por categoría",
    },
    "alza": {
        "sql": f"""SELECT p.name AS producto, s.name AS proveedor,
            ch_new.unit_cost AS costo_nuevo, ch_old.unit_cost AS costo_anterior,
            ROUND((ch_new.unit_cost-ch_old.unit_cost)/NULLIF(ch_old.unit_cost,0)*100,2) AS incremento_pct,
            ch_new.effective_date AS fecha_alza
        FROM (SELECT DISTINCT ON (product_id) product_id, unit_cost, effective_date
              FROM {S}.product_cost_history ORDER BY product_id, effective_date DESC) ch_new
        JOIN (SELECT DISTINCT ON (product_id) product_id, unit_cost
              FROM {S}.product_cost_history ORDER BY product_id, effective_date) ch_old
            ON ch_old.product_id=ch_new.product_id AND ch_old.unit_cost != ch_new.unit_cost
        JOIN {S}.products p ON p.product_id=ch_new.product_id
        JOIN {S}.suppliers s ON s.supplier_id=p.supplier_id
        WHERE (ch_new.unit_cost-ch_old.unit_cost)/NULLIF(ch_old.unit_cost,0)*100 >= 5
        ORDER BY incremento_pct DESC LIMIT 20""",
        "chart": "bar", "x": "producto", "y": "incremento_pct", "label": "Alzas de costo ≥5%",
    },
}

KEYWORDS = {
    "margen por vendedor": ["margen", "vendedor"],
    "top producto": ["producto", "top", "artículo"],
    "descuento": ["descuento", "descuentos"],
    "cliente": ["cliente", "clientes", "cuenta"],
    "tendencia": ["tendencia", "mes", "mensual", "tiempo"],
    "proveedor": ["proveedor", "proveedores"],
    "sucursal": ["sucursal", "sucursales", "bodega", "almacén"],
    "categoria": ["categoría", "categoria", "categorías", "tipo"],
    "alza": ["alza", "alzas", "incremento", "costo"],
}


class ChatRequest(BaseModel):
    pregunta: str


@router.post("")
async def chat_query(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "respuesta": "DATABASE_URL no configurado"}

    p = req.pregunta.lower()
    matched_key = None
    best_score = 0

    for key, keywords in KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in p)
        if score > best_score:
            best_score = score
            matched_key = key

    if not matched_key or best_score == 0:
        return {
            "respuesta": "No encontré una consulta específica. Prueba con: margen por vendedor, top productos, descuentos, clientes, tendencia mensual, proveedores, sucursales, categorías, o alzas de costo.",
            "sugerencias": list(QUERY_MAP.keys()),
            "tabla": [],
            "query_usada": None,
            "chart": None,
        }

    qinfo = QUERY_MAP[matched_key]
    try:
        r = await db.execute(text(qinfo["sql"]))
        rows = [dict(row) for row in r.mappings().all()]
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
            "fuente": f"schema: {S}",
        }
    except Exception as e:
        return {"error": str(e), "respuesta": f"Error al ejecutar la consulta: {e}", "tabla": [], "query_usada": qinfo["sql"]}


@router.get("/reports")
async def list_reports():
    return {"reports": list(reversed(_saved_reports)), "total": len(_saved_reports)}


class ReportSave(BaseModel):
    pregunta: str
    respuesta: str
    tabla: list
    chart: Optional[dict] = None


@router.post("/reports")
async def save_report(body: ReportSave):
    report = {
        "id": str(uuid.uuid4())[:8],
        "pregunta": body.pregunta,
        "respuesta": body.respuesta,
        "tabla": body.tabla,
        "chart": body.chart,
        "saved_at": datetime.now().isoformat(),
    }
    _saved_reports.append(report)
    return report
