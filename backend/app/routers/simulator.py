"""
/api/simulator — simulador ¿Qué pasa si...?
Schema: torvalia.

POST /api/simulator/run  — { entity_type, entity_value, new_price_pct_change, volume_change_pct }
GET  /api/simulator/scenarios
POST /api/simulator/scenarios  — save a named scenario
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from pydantic import BaseModel
from typing import Optional
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/simulator", tags=["simulator"])

MARGIN_FLOOR_PCT = 18.0  # §2.1 POL-FIN-004 v3.2
POLICY_REF = "§2.1 POL-FIN-004 v3.2"
CURRENCY = "MXN"

# In-memory scenario store
_scenarios: list[dict] = []


class SimRequest(BaseModel):
    entity_type: str   # product | supplier | category | customer | branch
    entity_value: str
    new_price_pct_change: float = 0.0
    volume_change_pct: float = 0.0
    cost_change_pct: float = 0.0
    months: int = 3


class ScenarioSave(BaseModel):
    name: str
    request: dict
    result: dict


def _build_where(entity_type: str, entity_value: str, params: dict):
    if entity_type == "product":
        return f"AND p.name ILIKE :ev", {**params, "ev": f"%{entity_value}%"}
    elif entity_type == "supplier":
        return f"AND s.name ILIKE :ev", {**params, "ev": f"%{entity_value}%"}
    elif entity_type == "category":
        return f"AND p.category ILIKE :ev", {**params, "ev": f"%{entity_value}%"}
    elif entity_type == "customer":
        return f"AND c.name ILIKE :ev", {**params, "ev": f"%{entity_value}%"}
    elif entity_type == "branch":
        return f"AND w.name ILIKE :ev", {**params, "ev": f"%{entity_value}%"}
    return "", params


@router.get("/options")
async def get_entity_options(entity_type: str = "product", db: AsyncSession = Depends(get_db)):
    """Return distinct values for the given entity_type to populate dropdowns."""
    if db is None:
        return {"options": []}
    try:
        if entity_type == "product":
            q = f"SELECT DISTINCT name FROM {DB_SCHEMA}.products WHERE name IS NOT NULL ORDER BY name LIMIT 500"
        elif entity_type == "supplier":
            q = f"SELECT DISTINCT name FROM {DB_SCHEMA}.suppliers WHERE name IS NOT NULL ORDER BY name LIMIT 500"
        elif entity_type == "category":
            q = f"SELECT DISTINCT category FROM {DB_SCHEMA}.products WHERE category IS NOT NULL ORDER BY category LIMIT 200"
        elif entity_type == "customer":
            q = f"SELECT DISTINCT name FROM {DB_SCHEMA}.customers WHERE name IS NOT NULL ORDER BY name LIMIT 500"
        elif entity_type == "branch":
            q = f"SELECT DISTINCT name FROM {DB_SCHEMA}.warehouses WHERE name IS NOT NULL ORDER BY name LIMIT 200"
        else:
            return {"options": []}
        rows = await db.execute(text(q))
        col = "category" if entity_type == "category" else "name"
        return {"options": [r[0] for r in rows.fetchall() if r[0]]}
    except Exception as e:
        return {"options": [], "error": str(e)}


@router.post("/run")
async def run_simulation(req: SimRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato"}

    params: dict = {"months": req.months}
    extra_where, params = _build_where(req.entity_type, req.entity_value, params)

    # Need to join suppliers/warehouses/customers based on entity
    extra_joins = ""
    if req.entity_type == "supplier":
        extra_joins = f"JOIN {DB_SCHEMA}.suppliers s ON s.supplier_id = p.supplier_id"
    elif req.entity_type == "customer":
        extra_joins = f"JOIN {DB_SCHEMA}.customers c ON c.customer_id = so.customer_id"
    elif req.entity_type == "branch":
        extra_joins = f"JOIN {DB_SCHEMA}.warehouses w ON w.warehouse_id = so.warehouse_id"

    try:
        r = await db.execute(text(f"""
            SELECT
                COUNT(DISTINCT so.order_id) AS pedidos,
                SUM(sol.qty) AS unidades,
                SUM(sol.qty * sol.unit_price) AS venta_total_mxn,
                SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_total_mxn,
                SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                    NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
                AVG(sol.discount_pct) AS descuento_promedio,
                MAX(so.order_date) AS ultimo_pedido
            FROM {DB_SCHEMA}.sales_order_lines sol
            JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
            JOIN {DB_SCHEMA}.products p ON p.product_id = sol.product_id
            {extra_joins}
            WHERE so.status != 'cancelled'
              AND so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders)
                                    - INTERVAL '1 month' * :months
              {extra_where}
        """), params)
        base = r.mappings().fetchone()

        if not base or not base["venta_total_mxn"]:
            return {
                "error": "sin_dato",
                "message": f"No se encontraron ventas para {req.entity_type}='{req.entity_value}' en los últimos {req.months} meses.",
            }

        venta = float(base["venta_total_mxn"] or 0)
        costo = float(base["costo_total_mxn"] or 0)
        margen_base = float(base["margen_pct"] or 0)

        price_f = 1 + req.new_price_pct_change / 100
        cost_f = 1 + req.cost_change_pct / 100
        vol_f = 1 + req.volume_change_pct / 100

        def calc(pf, cf, vf):
            v = venta * pf * vf
            c = costo * cf * vf
            m = v - c
            mp = m / v * 100 if v else 0
            return {
                "venta_total_mxn": round(v, 2),
                "costo_total_mxn": round(c, 2),
                "margen_total_mxn": round(m, 2),
                "margen_pct": round(mp, 2),
                "bajo_piso_politica": mp < MARGIN_FLOOR_PCT,
                "piso_politica_pct": MARGIN_FLOOR_PCT,
                "policy_ref": POLICY_REF,
            }

        prudente = calc(price_f * 0.95, cost_f * 1.05, vol_f * 0.9)
        esperado = calc(price_f, cost_f, vol_f)
        exigente = calc(price_f * 1.05, cost_f * 0.95, vol_f * 1.1)

        prudente["escenario"] = "Prudente"
        prudente["precio_delta_pct"] = round(req.new_price_pct_change - 5, 1)
        prudente["volumen_delta_pct"] = round(req.volume_change_pct - 10, 1)
        esperado["escenario"] = "Esperado"
        esperado["precio_delta_pct"] = round(req.new_price_pct_change, 1)
        esperado["volumen_delta_pct"] = round(req.volume_change_pct, 1)
        exigente["escenario"] = "Exigente"
        exigente["precio_delta_pct"] = round(req.new_price_pct_change + 5, 1)
        exigente["volumen_delta_pct"] = round(req.volume_change_pct + 10, 1)

        return {
            "entity_type": req.entity_type,
            "entity_value": req.entity_value,
            "base": {
                "pedidos": int(base["pedidos"] or 0),
                "unidades": int(base["unidades"] or 0),
                "venta_total_mxn": venta,
                "costo_total_mxn": costo,
                "margen_total_mxn": float(base["margen_total_mxn"] or 0),
                "margen_pct": round(margen_base, 2),
                "descuento_promedio": round(float(base["descuento_promedio"] or 0), 2),
                "periodo_meses": req.months,
                "ultimo_pedido": str(base["ultimo_pedido"])[:10] if base["ultimo_pedido"] else None,
                "formula": "SUM((unit_price-unit_cost)*qty) / SUM(unit_price*qty) * 100",
                "currency": CURRENCY,
            },
            "scenarios": [prudente, esperado, exigente],
            "supuestos": {
                "cambio_precio_pct": req.new_price_pct_change,
                "cambio_costo_pct": req.cost_change_pct,
                "cambio_volumen_pct": req.volume_change_pct,
            },
            "advertencia": "Proyección estimada. Supuestos editables. No es garantía.",
            "fuente": f"{DB_SCHEMA}.sales_order_lines + sales_orders (últimos {req.months} meses desde último dato)",
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/scenarios")
async def list_scenarios():
    return {"scenarios": _scenarios, "total": len(_scenarios)}


@router.post("/scenarios")
async def save_scenario(body: ScenarioSave):
    _scenarios.append({
        "id": str(uuid.uuid4())[:8],
        "name": body.name,
        "request": body.request,
        "result": body.result,
        "saved_at": datetime.now().isoformat(),
    })
    return {"scenarios": _scenarios, "total": len(_scenarios)}
