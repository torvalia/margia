"""
/api/chat — natural-language data queries.
Translates user questions to safe read-only SQL and returns results + chart hint.
No LLM available → uses rule-based query builder; shows the SQL used.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from pydantic import BaseModel
from typing import Optional
import re

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    question: str
    save_as_report: Optional[bool] = False
    report_name: Optional[str] = None


# Stored reports (in-memory; no DB writes)
_reports: list[dict] = []


KEYWORD_QUERIES = [
    (r"vend\w+.*menor.*margen|menor.*margen.*vend", "SELECT vendedor, ROUND(AVG(margen)::numeric*100,2) as margen_pct, SUM(precio_venta) as venta FROM {sales} GROUP BY vendedor ORDER BY margen_pct ASC LIMIT 10", "bar", "Vendedores con menor margen"),
    (r"vend\w+.*mayor.*margen|mayor.*margen.*vend", "SELECT vendedor, ROUND(AVG(margen)::numeric*100,2) as margen_pct, SUM(precio_venta) as venta FROM {sales} GROUP BY vendedor ORDER BY margen_pct DESC LIMIT 10", "bar", "Vendedores con mayor margen"),
    (r"producto.*top|top.*producto|mejor.*producto|producto.*mayor.*venta", "SELECT producto, SUM(precio_venta) as venta_total FROM {sales} GROUP BY producto ORDER BY venta_total DESC LIMIT 10", "bar", "Productos por venta"),
    (r"evoluci|tendencia|mes.*mes|mensual", "SELECT DATE_TRUNC('month',fecha) as mes, ROUND(SUM(precio_venta-costo)/NULLIF(SUM(precio_venta),0)*100,2) as margen_pct, SUM(precio_venta) as venta FROM {sales} GROUP BY 1 ORDER BY 1", "line", "Tendencia mensual de margen"),
    (r"sucursal|branch|tienda", "SELECT sucursal, ROUND(AVG(margen)::numeric*100,2) as margen_pct, SUM(precio_venta) as venta FROM {sales} GROUP BY sucursal ORDER BY venta DESC LIMIT 10", "bar", "Margen por sucursal"),
    (r"cliente.*top|top.*cliente|mejor.*cliente|cliente.*mayor", "SELECT cliente, SUM(precio_venta) as venta_total, ROUND(AVG(margen)::numeric*100,2) as margen_pct FROM {sales} GROUP BY cliente ORDER BY venta_total DESC LIMIT 10", "bar", "Clientes por venta"),
    (r"categoria|categor", "SELECT categoria, ROUND(AVG(margen)::numeric*100,2) as margen_pct, SUM(precio_venta) as venta FROM {sales} GROUP BY categoria ORDER BY venta DESC LIMIT 10", "bar", "Margen por categoría"),
    (r"descuento.*promedio|promedio.*descuento", "SELECT vendedor, ROUND(AVG(descuento)::numeric*100,2) as desc_prom_pct, COUNT(*) as pedidos FROM {sales} GROUP BY vendedor ORDER BY desc_prom_pct DESC LIMIT 10", "bar", "Descuento promedio por vendedor"),
    (r"total.*venta|venta.*total", "SELECT DATE_TRUNC('month',fecha) as mes, SUM(precio_venta) as venta_total FROM {sales} GROUP BY 1 ORDER BY 1", "line", "Ventas totales por mes"),
]


async def _find_sales(db):
    candidates = ["ventas","pedidos","ordenes","sales","orders","lineas_pedido","detalle_pedido","order_lines","sale_lines"]
    r = await db.execute(text("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    return row[0] if row else None


async def _get_columns(db, table):
    r = await db.execute(text("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=:t"), {"t": table})
    return [c[0] for c in r.fetchall()]


def _adapt_query(q_template: str, tname: str, cols: list[str]) -> str:
    """Replace placeholder column names with actual column names found in the table."""
    def find(kws):
        for c in cols:
            if any(k in c.lower() for k in kws):
                return c
        return None

    q = q_template.replace("{sales}", f'"{tname}"')
    # Replace common column references
    replacements = {
        "vendedor": find(["vendedor","vendor","seller"]) or "vendedor",
        "margen": find(["margen","margin"]) or "margen",
        "precio_venta": find(["precio_venta","precio","price","total","importe","revenue"]) or "precio_venta",
        "costo": find(["costo","cost"]) or "costo",
        "fecha": find(["fecha","date"]) or "fecha",
        "producto": find(["producto","product","sku"]) or "producto",
        "sucursal": find(["sucursal","branch","tienda"]) or "sucursal",
        "cliente": find(["cliente","customer"]) or "cliente",
        "categoria": find(["categoria","category","familia"]) or "categoria",
        "descuento": find(["descuento","discount","dto"]) or "descuento",
    }
    for placeholder, actual in replacements.items():
        q = q.replace(placeholder, actual)
    return q


@router.post("")
async def ask(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato", "answer": "Base de datos no disponible"}

    question_lower = req.question.lower()
    sales_table = await _find_sales(db)

    if not sales_table:
        return {
            "question": req.question,
            "answer": "No se encontró tabla de ventas reconocible en la base de datos.",
            "sql": None,
            "data": [],
            "chart_type": None,
        }

    cols = await _get_columns(db, sales_table)

    # Match question to a template
    matched_q = None
    chart_type = "table"
    chart_title = req.question

    for pattern, q_template, ctype, ctitle in KEYWORD_QUERIES:
        if re.search(pattern, question_lower):
            matched_q = _adapt_query(q_template, sales_table, cols)
            chart_type = ctype
            chart_title = ctitle
            break

    if not matched_q:
        # Generic fallback: aggregate query on the sales table
        def find(kws):
            for c in cols:
                if any(k in c.lower() for k in kws):
                    return c
            return None
        p = find(["precio_venta","precio","price","total","importe","revenue"])
        c = find(["costo","cost"])
        d = find(["fecha","date"])
        if p and c and d:
            matched_q = f'SELECT DATE_TRUNC(\'month\',"{d}") as mes, ROUND(SUM("{p}"-"{c}")/NULLIF(SUM("{p}"),0)*100,2) as margen_pct, SUM("{p}") as venta FROM "{sales_table}" GROUP BY 1 ORDER BY 1'
            chart_type = "line"
            chart_title = "Margen mensual"
        else:
            return {
                "question": req.question,
                "answer": "No pude construir una consulta para esa pregunta. Intenta con: 'vendedores con menor margen', 'top productos', 'tendencia mensual', etc.",
                "sql": None,
                "data": [],
                "chart_type": None,
            }

    try:
        r = await db.execute(text(matched_q))
        rows = r.fetchall()
        keys = list(r.keys()) if hasattr(r, 'keys') else [f"col{i}" for i in range(len(rows[0]) if rows else 0)]
        data = [dict(zip(keys, row)) for row in rows]
        # Convert non-serializable types
        for d_row in data:
            for k, v in d_row.items():
                if hasattr(v, 'isoformat'):
                    d_row[k] = v.isoformat()
                elif v is not None:
                    try:
                        d_row[k] = float(v) if isinstance(v, (int, float)) else str(v)
                    except Exception:
                        d_row[k] = str(v)

        answer_text = f"Resultado de la consulta sobre '{sales_table}': {len(data)} filas."

        if req.save_as_report and req.report_name:
            _reports.append({
                "id": len(_reports) + 1,
                "name": req.report_name,
                "question": req.question,
                "sql": matched_q,
                "data": data,
                "chart_type": chart_type,
                "chart_title": chart_title,
            })

        return {
            "question": req.question,
            "answer": answer_text,
            "sql": matched_q,
            "table": sales_table,
            "data": data,
            "chart_type": chart_type,
            "chart_title": chart_title,
        }
    except Exception as e:
        return {"question": req.question, "answer": f"Error ejecutando consulta: {e}", "sql": matched_q, "data": [], "chart_type": None}


@router.get("/reports")
async def get_reports():
    return {"reports": _reports}
