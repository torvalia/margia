"""
/api/simulator — what-if margin simulator.
Supports product / supplier / category / customer / branch.
Returns conservative / expected / aggressive scenarios.
Scenarios are stored in-memory per session (read-only; no DB writes).
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from app import policy as pol
from pydantic import BaseModel
from typing import Optional, Literal
import uuid

router = APIRouter(prefix="/api/simulator", tags=["simulator"])

DB_SCHEMA = "torvalia"

_scenarios: dict[str, dict] = {}


class SimRequest(BaseModel):
    entity_type: Literal["product", "supplier", "category", "customer", "branch"]
    entity_value: str
    new_price_pct_change: Optional[float] = None
    new_discount_pct: Optional[float] = None
    volume_change_pct: Optional[float] = 0.0


class SavedScenario(BaseModel):
    name: str
    description: Optional[str] = None
    request: SimRequest
    result: dict


@router.get("/options")
async def get_options(entity_type: str, db: AsyncSession = Depends(get_db)):
    """Return distinct values for the given entity type."""
    if db is None:
        return {"options": [], "error": "sin_dato"}

    candidates = ["ventas","pedidos","ordenes","sales","orders","lineas_pedido","detalle_pedido","order_lines","sale_lines","sales_order_lines"]
    r = await db.execute(text(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='{DB_SCHEMA}' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    if not row:
        return {"options": [], "error": "sin_dato"}

    tname = row[0]
    r2 = await db.execute(text(f"SELECT column_name FROM information_schema.columns WHERE table_schema='{DB_SCHEMA}' AND table_name=:t"), {"t": tname})
    cols = [c[0] for c in r2.fetchall()]

    def find(kws):
        for c in cols:
            if any(k in c.lower() for k in kws):
                return c
        return None

    entity_col_map = {
        "product": find(["producto","product","sku","product_name","item"]),
        "supplier": find(["proveedor","supplier","vendor","supplier_name"]),
        "category": find(["categoria","category","familia","product_category"]),
        "customer": find(["cliente","customer","client","customer_name"]),
        "branch": find(["sucursal","branch","tienda","location"]),
    }
    col = entity_col_map.get(entity_type)
    if not col:
        return {"options": [], "error": f"No se encontró columna para '{entity_type}'"}

    try:
        r3 = await db.execute(text(f'SELECT DISTINCT "{col}"::text FROM {DB_SCHEMA}."{tname}" WHERE "{col}" IS NOT NULL ORDER BY 1 LIMIT 200'))
        return {"options": [row[0] for row in r3.fetchall()], "entity_type": entity_type, "column": col, "table": tname}
    except Exception as e:
        return {"options": [], "error": str(e)}


@router.post("/run")
async def run_simulation(req: SimRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato"}

    candidates = ["ventas","pedidos","ordenes","sales","orders","lineas_pedido","detalle_pedido","order_lines","sale_lines","sales_order_lines"]
    r = await db.execute(text(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='{DB_SCHEMA}' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    if not row:
        return {"error": "sin_dato", "message": "No se encontró tabla de ventas"}

    tname = row[0]
    r2 = await db.execute(text(f"SELECT column_name FROM information_schema.columns WHERE table_schema='{DB_SCHEMA}' AND table_name=:t"), {"t": tname})
    cols = [c[0] for c in r2.fetchall()]

    def find(kws):
        for c in cols:
            if any(k in c.lower() for k in kws):
                return c
        return None

    price_col = find(["unit_price","precio_venta","precio","price","total","importe","revenue"])
    cost_col = find(["unit_cost","costo","cost"])
    date_col = find(["fecha","date","order_date","created_at"])
    entity_cols = {
        "product": find(["producto","product","sku","product_name"]),
        "supplier": find(["proveedor","supplier","supplier_name"]),
        "category": find(["categoria","category","familia","product_category"]),
        "customer": find(["cliente","customer","customer_name"]),
        "branch": find(["sucursal","branch","tienda","location"]),
    }
    entity_col = entity_cols.get(req.entity_type)

    if not entity_col or not price_col or not cost_col:
        return {"error": "sin_dato", "message": f"Columnas insuficientes para simular '{req.entity_type}'. Encontradas: price={price_col}, cost={cost_col}, entity={entity_col}"}

    try:
        date_filter = f'AND "{date_col}" IS NOT NULL' if date_col else ""
        q = f"""
            SELECT
                SUM("{price_col}"::numeric) as total_venta,
                SUM("{cost_col}"::numeric) as total_costo,
                COUNT(*) as lineas,
                MAX("{date_col}") as ultimo_dato
            FROM {DB_SCHEMA}."{tname}"
            WHERE "{entity_col}"::text = :val
            {date_filter}
        """

        r3 = await db.execute(text(q), {"val": req.entity_value})
        row = r3.fetchone()

        if not row or row[0] is None:
            return {"error": "sin_dato", "message": f"No hay datos para {req.entity_type}='{req.entity_value}'"}

        base_venta = float(row[0] or 0)
        base_costo = float(row[1] or 0)
        num_lineas = int(row[2] or 0)
        ultimo_dato = str(row[3]) if row[3] else None

        base_margin_pct = (base_venta - base_costo) / base_venta * 100 if base_venta else 0

        def _scenario(price_delta_pct, vol_delta_pct, label):
            new_price = base_venta * (1 + price_delta_pct / 100)
            new_volume = 1 + vol_delta_pct / 100
            adj_venta = new_price * new_volume
            adj_costo = base_costo * new_volume
            margin = (adj_venta - adj_costo) / adj_venta * 100 if adj_venta else 0
            margin_amount = adj_venta - adj_costo
            below_floor = margin < pol.MARGIN_FLOOR_PCT
            return {
                "escenario": label,
                "precio_delta_pct": round(price_delta_pct, 2),
                "volumen_delta_pct": round(vol_delta_pct, 2),
                "venta_total_mxn": round(adj_venta, 2),
                "costo_total_mxn": round(adj_costo, 2),
                "margen_pct": round(margin, 2),
                "margen_monto_mxn": round(margin_amount, 2),
                "bajo_piso_politica": below_floor,
                "piso_politica_pct": pol.MARGIN_FLOOR_PCT,
                "policy_ref": "§2.1",
                "currency": "MXN",
            }

        price_chg = req.new_price_pct_change or 0
        vol_chg = req.volume_change_pct or 0

        scenarios = [
            _scenario(price_chg * 0.5, vol_chg * 1.1, "Prudente"),
            _scenario(price_chg, vol_chg, "Esperado"),
            _scenario(price_chg * 1.3, vol_chg * 0.9, "Exigente"),
        ]

        return {
            "entity_type": req.entity_type,
            "entity_value": req.entity_value,
            "base": {
                "venta_total_mxn": round(base_venta, 2),
                "costo_total_mxn": round(base_costo, 2),
                "margen_pct": round(base_margin_pct, 2),
                "num_lineas": num_lineas,
                "ultimo_dato": ultimo_dato,
                "currency": "MXN",
                "formula": f"(venta - costo) / venta × 100 — {DB_SCHEMA}.{tname}, columnas {price_col} / {cost_col}",
            },
            "scenarios": scenarios,
            "simulation": True,
            "note": "Estimación — los supuestos de volumen son editables. No es una garantía.",
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/scenarios")
async def list_scenarios():
    return {"scenarios": list(_scenarios.values())}


@router.post("/scenarios")
async def save_scenario(scenario: SavedScenario):
    sid = str(uuid.uuid4())[:8]
    _scenarios[sid] = {"id": sid, "name": scenario.name, "description": scenario.description, "result": scenario.result}
    return {"id": sid, "saved": True}


@router.delete("/scenarios/{sid}")
async def delete_scenario(sid: str):
    _scenarios.pop(sid, None)
    return {"deleted": sid}
