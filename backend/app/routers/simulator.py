"""
/api/simulator — what-if simulation for price/discount changes.
Uses real TORVALIA schema.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from typing import Optional
from datetime import date

router = APIRouter(prefix="/api/simulator", tags=["simulator"])

# In-memory scenario store (per process, resets on restart — by design for read-only app)
_scenarios: dict = {}
_scenario_counter = 0


@router.get("/options")
async def get_options(
    entity_type: str = Query(..., description="product|category|customer|branch|supplier|vendor"),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_base", "options": []}

    OPTION_QUERIES = {
        "product": "SELECT DISTINCT name FROM torvalia.products WHERE active = true ORDER BY name LIMIT 200",
        "category": "SELECT DISTINCT category FROM torvalia.products WHERE category IS NOT NULL ORDER BY category",
        "customer": "SELECT DISTINCT name FROM torvalia.customers WHERE status = 'active' ORDER BY name LIMIT 200",
        "branch": "SELECT DISTINCT name FROM torvalia.warehouses ORDER BY name",
        "supplier": "SELECT DISTINCT name FROM torvalia.suppliers ORDER BY name",
        "vendor": "SELECT DISTINCT full_name FROM torvalia.employees ORDER BY full_name",
    }

    q = OPTION_QUERIES.get(entity_type)
    if not q:
        return {"error": f"entity_type '{entity_type}' no válido", "options": []}

    try:
        r = await db.execute(text(q))
        options = [row[0] for row in r.fetchall() if row[0]]
        return {"entity_type": entity_type, "options": options, "total": len(options)}
    except Exception as e:
        return {"error": str(e), "options": []}


@router.post("/run")
async def run_simulation(
    entity_type: str = Query(...),
    entity_value: str = Query(...),
    new_price_pct: Optional[float] = Query(None, description="% change in price, e.g. 5.0 means +5%"),
    new_discount_pct: Optional[float] = Query(None, description="New discount cap in %, e.g. 10.0"),
    volume_assumption: float = Query(1.0, description="Volume multiplier, e.g. 0.95 for -5% volume"),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_base"}

    ENTITY_FILTERS = {
        "product": ("p.name", "JOIN torvalia.products p ON p.product_id = sol.product_id JOIN torvalia.sales_orders so ON so.order_id = sol.order_id"),
        "category": ("p.category", "JOIN torvalia.products p ON p.product_id = sol.product_id JOIN torvalia.sales_orders so ON so.order_id = sol.order_id"),
        "customer": ("c.name", "JOIN torvalia.sales_orders so ON so.order_id = sol.order_id JOIN torvalia.customers c ON c.customer_id = so.customer_id"),
        "branch": ("w.name", "JOIN torvalia.sales_orders so ON so.order_id = sol.order_id JOIN torvalia.warehouses w ON w.warehouse_id = so.warehouse_id"),
        "supplier": ("s.name", "JOIN torvalia.products p ON p.product_id = sol.product_id JOIN torvalia.suppliers s ON s.supplier_id = p.supplier_id JOIN torvalia.sales_orders so ON so.order_id = sol.order_id"),
        "vendor": ("e.full_name", "JOIN torvalia.sales_orders so ON so.order_id = sol.order_id JOIN torvalia.employees e ON e.employee_id = so.sales_rep_id"),
    }

    cfg = ENTITY_FILTERS.get(entity_type)
    if not cfg:
        return {"error": f"entity_type '{entity_type}' no válido"}

    filter_col, joins = cfg

    try:
        # Baseline metrics
        base_r = await db.execute(text(f"""
            SELECT
                ROUND(SUM(sol.unit_price * sol.qty), 2) as revenue,
                ROUND(SUM(sol.unit_cost * sol.qty), 2) as cost,
                ROUND(SUM(sol.unit_price * sol.qty - sol.unit_cost * sol.qty), 2) as margin_abs,
                ROUND(SUM(sol.unit_price * sol.qty - sol.unit_cost * sol.qty) / NULLIF(SUM(sol.unit_price * sol.qty), 0) * 100, 2) as margin_pct,
                ROUND(AVG(sol.discount_pct) * 100, 2) as avg_discount_pct,
                COUNT(*) as num_lines,
                SUM(sol.qty) as total_units,
                MAX(so.order_date) as last_date
            FROM torvalia.sales_order_lines sol
            {joins}
            WHERE {filter_col}::text = :val
        """), {"val": entity_value})

        base = base_r.fetchone()
        if not base or not base[0]:
            return {"error": "sin_dato", "message": f"No se encontraron datos para {entity_type}='{entity_value}'"}

        base_rev = float(base[0])
        base_cost = float(base[1])
        base_margin_abs = float(base[2])
        base_margin_pct = float(base[3]) if base[3] else 0
        base_avg_disc = float(base[4]) if base[4] else 0

        # Simulate scenarios
        price_mult = 1 + (new_price_pct or 0) / 100
        disc_reduction = (base_avg_disc - (new_discount_pct or base_avg_disc)) / 100 if new_discount_pct is not None else 0

        scenarios = []
        for label, vol_mult, p_mult in [
            ("Prudente", volume_assumption * 0.95, price_mult * 0.98),
            ("Esperado", volume_assumption, price_mult),
            ("Exigente", volume_assumption * 1.05, price_mult * 1.02),
        ]:
            new_rev = base_rev * p_mult * vol_mult + base_rev * disc_reduction * vol_mult
            new_cost = base_cost * vol_mult
            new_margin_abs = new_rev - new_cost
            new_margin_pct = new_margin_abs / new_rev * 100 if new_rev else 0
            scenarios.append({
                "scenario": label,
                "volume_mult": round(vol_mult, 3),
                "price_mult": round(p_mult, 3),
                "new_revenue_mxn": round(new_rev, 2),
                "new_cost_mxn": round(new_cost, 2),
                "new_margin_abs_mxn": round(new_margin_abs, 2),
                "new_margin_pct": round(new_margin_pct, 2),
                "delta_margin_abs_mxn": round(new_margin_abs - base_margin_abs, 2),
                "delta_margin_pct": round(new_margin_pct - base_margin_pct, 2),
            })

        return {
            "entity_type": entity_type,
            "entity_value": entity_value,
            "today": str(date.today()),
            "last_data_date": str(base[7]) if base[7] else None,
            "inputs": {
                "new_price_pct": new_price_pct,
                "new_discount_pct": new_discount_pct,
                "volume_assumption": volume_assumption,
            },
            "baseline": {
                "revenue_mxn": base_rev,
                "cost_mxn": base_cost,
                "margin_abs_mxn": base_margin_abs,
                "margin_pct": base_margin_pct,
                "avg_discount_pct": base_avg_disc,
                "num_lines": int(base[5]) if base[5] else 0,
                "total_units": float(base[6]) if base[6] else 0,
            },
            "scenarios": scenarios,
            "currency": "MXN",
            "source_tables": "torvalia.sales_order_lines + sales_orders",
            "note": "Estimación — los escenarios son proyecciones, no garantías. Revisa los supuestos antes de usar.",
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/scenarios")
async def list_scenarios():
    return {"scenarios": list(_scenarios.values()), "total": len(_scenarios)}


@router.post("/scenarios/save")
async def save_scenario(name: str = Query(...), entity_type: str = Query(...), entity_value: str = Query(...)):
    global _scenario_counter
    _scenario_counter += 1
    _scenarios[str(_scenario_counter)] = {
        "id": str(_scenario_counter),
        "name": name,
        "entity_type": entity_type,
        "entity_value": entity_value,
        "saved_at": str(date.today()),
    }
    return {"saved": True, "id": str(_scenario_counter)}
