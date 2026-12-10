"""
/api/chat — natural-language data queries.
Translates user questions to safe read-only SQL and returns results + chart hint.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from pydantic import BaseModel
from typing import Optional
import re

router = APIRouter(prefix="/api/chat", tags=["chat"])

DB_SCHEMA = "torvalia"

class ChatRequest(BaseModel):
    question: str
    save_as_report: Optional[bool] = False
    report_name: Optional[str] = None


_reports: list[dict] = []

KEYWORD_QUERIES = [
    (r"vend\w+.*menor.*margen|menor.*margen.*vend", "SELECT {vendor} as vendedor, ROUND(SUM({price}-{cost})/NULLIF(SUM({price}),0)*100,2) as margen_pct, SUM({price}) as venta FROM {schema}.{sales} GROUP BY {vendor} ORDER BY margen_pct ASC NULLS LAST LIMIT 10", "bar", "Vendedores con menor margen"),
    (r"vend\w+.*mayor.*margen|mayor.*margen.*vend", "SELECT {vendor} as vendedor, ROUND(SUM({price}-{cost})/NULLIF(SUM({price}),0)*100,2) as margen_pct, SUM({price}) as venta FROM {schema}.{sales} GROUP BY {vendor} ORDER BY margen_pct DESC NULLS LAST LIMIT 10", "bar", "Vendedores con mayor margen"),
    (r"producto.*top|top.*producto|mejor.*producto|producto.*mayor.*venta", "SELECT {product} as producto, SUM({price}) as venta_total FROM {schema}.{sales} GROUP BY {product} ORDER BY venta_total DESC NULLS LAST LIMIT 10", "bar", "Productos por venta"),
    (r"evoluci|tendencia|mes.*mes|mensual", "SELECT DATE_TRUNC('month',{date}) as mes, ROUND(SUM({price}-{cost})/NULLIF(SUM({price}),0)*100,2) as margen_pct, SUM({price}) as venta FROM {schema}.{sales} GROUP BY 1 ORDER BY 1", "line", "Tendencia mensual de margen"),
    (r"sucursal|branch|tienda", "SELECT {branch} as sucursal, ROUND(SUM({price}-{cost})/NULLIF(SUM({price}),0)*100,2) as margen_pct, SUM({price}) as venta FROM {schema}.{sales} GROUP BY {branch} ORDER BY venta DESC NULLS LAST LIMIT 10", "bar", "Margen por sucursal"),
    (r"cliente.*top|top.*cliente|mejor.*cliente|cliente.*mayor", "SELECT {customer} as cliente, SUM({price}) as venta_total, ROUND(SUM({price}-{cost})/NULLIF(SUM({price}),0)*100,2) as margen_pct FROM {schema}.{sales} GROUP BY {customer} ORDER BY venta_total DESC NULLS LAST LIMIT 10", "bar", "Clientes por venta"),
    (r"categoria|categor", "SELECT {category} as categoria, ROUND(SUM({price}-{cost})/NULLIF(SUM({price}),0)*100,2) as margen_pct, SUM({price}) as venta FROM {schema}.{sales} GROUP BY {category} ORDER BY venta DESC NULLS LAST LIMIT 10", "bar", "Margen por categoría"),
    (r"descuento.*promedio|promedio.*descuento", "SELECT {vendor} as vendedor, ROUND(AVG({discount})*100,2) as desc_prom_pct, COUNT(*) as pedidos FROM {schema}.{sales} GROUP BY {vendor} ORDER BY desc_prom_pct DESC NULLS LAST LIMIT 10", "bar", "Descuento promedio por vendedor"),
    (r"total.*venta|venta.*total", "SELECT DATE_TRUNC('month',{date}) as mes, SUM({price}) as venta_total FROM {schema}.{sales} GROUP BY 1 ORDER BY 1", "line", "Ventas totales por mes"),
]


async def _find_sales(db):
    candidates = ["ventas","pedidos","ordenes","sales","orders","lineas_pedido","detalle_pedido","order_lines","sale_lines","sales_order_lines"]
    r = await db.execute(text(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='{DB_SCHEMA}' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    return row[0] if row else None


async def _get_columns(db, table):
    r = await db.execute(text(f"SELECT column_name FROM information_schema.columns WHERE table_schema='{DB_SCHEMA}' AND table_name=:t"), {"t": table})
    return [c[0] for c in r.fetchall()]


def _adapt_query(q_template: str, tname: str, cols: list[str]) -> str:
    def find(kws):
        for c in cols:
            if any(k in c.lower() for k in kws):
                return f'"{c}"'
        return None

    price = find(["unit_price","precio_venta","precio","price","total","importe","revenue"]) or '"precio_venta"'
    cost = find(["unit_cost","costo","cost"]) or '"costo"'
    date = find(["fecha","date","order_date","created_at"]) or '"fecha"'
    vendor = find(["vendedor","vendor","seller","sales_rep"]) or '"vendedor"'
    product = find(["producto","product","sku","product_name"]) or '"producto"'
    branch = find(["sucursal","branch","tienda","location"]) or '"sucursal"'
    customer = find(["cliente","customer","customer_name"]) or '"cliente"'
    category = find(["categoria","category","familia","product_category"]) or '"categoria"'
    discount = find(["descuento","discount","discount_pct"]) or '"descuento"'

    return (q_template
        .replace("{schema}", DB_SCHEMA)
        .replace("{sales}", f'"{tname}"')
        .replace("{price}", price)
        .replace("{cost}", cost)
        .replace("{date}", date)
        .replace("{vendor}", vendor)
        .replace("{product}", product)
        .replace("{branch}", branch)
        .replace("{customer}", customer)
        .replace("{category}", category)
        .replace("{discount}", discount)
    )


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
        def find(kws):
            for c in cols:
                if any(k in c.lower() for k in kws):
                    return f'"{c}"'
            return None
        p = find(["unit_price","precio_venta","precio","price","total","importe","revenue"])
        c = find(["unit_cost","costo","cost"])
        d = find(["fecha","date","order_date","created_at"])
        if p and c and d:
            matched_q = f'SELECT DATE_TRUNC(\'month\',{d}) as mes, ROUND(SUM({p}-{c})/NULLIF(SUM({p}),0)*100,2) as margen_pct, SUM({p}) as venta FROM {DB_SCHEMA}."{sales_table}" GROUP BY 1 ORDER BY 1'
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
        for d_row in data:
            for k, v in d_row.items():
                if hasattr(v, 'isoformat'):
                    d_row[k] = v.isoformat()
                elif v is not None and not isinstance(v, (int, float, str, bool)):
                    d_row[k] = str(v)

        answer_text = f"Resultado sobre tabla '{DB_SCHEMA}.{sales_table}': {len(data)} filas."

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
            "table": f"{DB_SCHEMA}.{sales_table}",
            "data": data,
            "chart_type": chart_type,
            "chart_title": chart_title,
        }
    except Exception as e:
        return {"question": req.question, "answer": f"Error ejecutando consulta: {e}", "sql": matched_q, "data": [], "chart_type": None}


@router.get("/reports")
async def get_reports():
    return {"reports": _reports}
