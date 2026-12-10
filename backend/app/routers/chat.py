"""
/api/chat — natural language data queries.
Uses real TORVALIA schema with verified column names.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from pydantic import BaseModel
from datetime import date

router = APIRouter(prefix="/api/chat", tags=["chat"])

_reports: list = []

PREDEFINED_QUERIES = [
    (
        r"vend.*menor.*margen|menor.*margen.*vend",
        """SELECT e.full_name as vendedor,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
           GROUP BY e.full_name ORDER BY margen_pct ASC NULLS LAST LIMIT 10""",
        "bar", "Vendedores con menor margen"
    ),
    (
        r"vend.*mayor.*margen|mayor.*margen.*vend",
        """SELECT e.full_name as vendedor,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
           GROUP BY e.full_name ORDER BY margen_pct DESC NULLS LAST LIMIT 10""",
        "bar", "Vendedores con mayor margen"
    ),
    (
        r"producto.*top|top.*producto|mejor.*producto|producto.*mayor.*venta",
        """SELECT p.name as producto, ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.products p ON p.product_id = sol.product_id
           GROUP BY p.name ORDER BY venta_mxn DESC NULLS LAST LIMIT 10""",
        "bar", "Productos por venta"
    ),
    (
        r"evoluci|tendencia|mes.*mes|mensual|margen.*tiempo",
        """SELECT DATE_TRUNC('month', so.order_date) as mes,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           GROUP BY 1 ORDER BY 1""",
        "line", "Tendencia mensual de margen"
    ),
    (
        r"sucursal|almac|bodega|branch",
        """SELECT w.name as sucursal,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           JOIN torvalia.warehouses w ON w.warehouse_id = so.warehouse_id
           GROUP BY w.name ORDER BY venta_mxn DESC NULLS LAST""",
        "bar", "Margen por sucursal"
    ),
    (
        r"cliente.*top|top.*cliente|mejor.*cliente|cliente.*mayor",
        """SELECT c.name as cliente, ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           JOIN torvalia.customers c ON c.customer_id = so.customer_id
           GROUP BY c.name ORDER BY venta_mxn DESC NULLS LAST LIMIT 10""",
        "bar", "Clientes por venta"
    ),
    (
        r"categor",
        """SELECT p.category as categoria,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.products p ON p.product_id = sol.product_id
           GROUP BY p.category ORDER BY venta_mxn DESC NULLS LAST""",
        "bar", "Margen por categoría"
    ),
    (
        r"descuento.*promedio|promedio.*descuento|desc.*prom",
        """SELECT e.full_name as vendedor,
               ROUND(AVG(sol.discount_pct)*100,2) as desc_prom_pct,
               COUNT(*) as pedidos
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id
           GROUP BY e.full_name ORDER BY desc_prom_pct DESC NULLS LAST LIMIT 10""",
        "bar", "Descuento promedio por vendedor"
    ),
    (
        r"total.*venta|venta.*total|resumen.*venta",
        """SELECT DATE_TRUNC('month', so.order_date) as mes,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_total_mxn,
               COUNT(DISTINCT so.order_id) as pedidos
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
           GROUP BY 1 ORDER BY 1""",
        "line", "Ventas totales por mes"
    ),
    (
        r"proveedor|supplier",
        """SELECT s.name as proveedor,
               ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct,
               ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn
           FROM torvalia.sales_order_lines sol
           JOIN torvalia.products p ON p.product_id = sol.product_id
           JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id
           GROUP BY s.name ORDER BY venta_mxn DESC NULLS LAST""",
        "bar", "Margen por proveedor"
    ),
]


class ChatRequest(BaseModel):
    question: str


@router.post("/query")
async def chat_query(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_base", "answer": "Base de datos no disponible."}

    import re
    q_lower = req.question.lower()

    matched_query = None
    matched_chart = "bar"
    matched_title = req.question

    for pattern, sql, chart_type, title in PREDEFINED_QUERIES:
        if re.search(pattern, q_lower):
            matched_query = sql
            matched_chart = chart_type
            matched_title = title
            break

    if not matched_query:
        # Generic fallback: try to answer about sales totals
        matched_query = """
            SELECT DATE_TRUNC('month', so.order_date) as mes,
                   ROUND(SUM(sol.unit_price*sol.qty),2) as venta_mxn,
                   ROUND(SUM(sol.unit_price*sol.qty - sol.unit_cost*sol.qty)/NULLIF(SUM(sol.unit_price*sol.qty),0)*100,2) as margen_pct
            FROM torvalia.sales_order_lines sol
            JOIN torvalia.sales_orders so ON so.order_id = sol.order_id
            GROUP BY 1 ORDER BY 1
        """
        matched_chart = "line"
        matched_title = "Resumen mensual (consulta general)"

    try:
        r = await db.execute(text(matched_query))
        rows = r.fetchall()
        columns = list(r.keys()) if hasattr(r, 'keys') else [f"col_{i}" for i in range(len(rows[0]) if rows else 0)]

        data = []
        for row in rows:
            data.append({columns[i]: (float(v) if hasattr(v, '__float__') else str(v) if v is not None else None)
                         for i, v in enumerate(row)})

        return {
            "question": req.question,
            "title": matched_title,
            "query_used": matched_query.strip(),
            "chart_type": matched_chart,
            "columns": columns,
            "data": data,
            "total_rows": len(data),
            "today": str(date.today()),
            "currency": "MXN",
        }
    except Exception as e:
        return {"error": str(e), "question": req.question}


@router.get("/reports")
async def list_reports():
    return {"reports": _reports, "total": len(_reports)}


@router.post("/reports/save")
async def save_report(title: str, question: str):
    _reports.append({"title": title, "question": question, "saved_at": str(date.today())})
    return {"saved": True, "total": len(_reports)}
