"""
/api/simulator — simulador ¿Qué pasa si...?
Schema: torvalia. Permite simular por producto, proveedor, categoría, cliente o sucursal.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/api/simulator", tags=["simulator"])


class SimulationRequest(BaseModel):
    tipo: str  # "producto" | "proveedor" | "categoria" | "cliente" | "sucursal"
    id_valor: Optional[str] = None
    nuevo_precio_pct: Optional[float] = None   # % de cambio en precio
    nuevo_costo_pct: Optional[float] = None    # % de cambio en costo
    nuevo_descuento_pct: Optional[float] = None
    volumen_pct: Optional[float] = None        # % de cambio en volumen
    meses: int = 3


@router.get("/options")
async def get_simulation_options(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato"}

    productos = await db.execute(text(f"""
        SELECT product_id::text AS id, name AS label, category
        FROM {DB_SCHEMA}.products WHERE active = true ORDER BY name LIMIT 100
    """))
    proveedores = await db.execute(text(f"""
        SELECT supplier_id::text AS id, name AS label FROM {DB_SCHEMA}.suppliers ORDER BY name
    """))
    categorias = await db.execute(text(f"""
        SELECT DISTINCT category AS id, category AS label FROM {DB_SCHEMA}.products ORDER BY category
    """))
    clientes = await db.execute(text(f"""
        SELECT customer_id::text AS id, name AS label FROM {DB_SCHEMA}.customers ORDER BY name LIMIT 100
    """))
    sucursales = await db.execute(text(f"""
        SELECT warehouse_id::text AS id, name AS label FROM {DB_SCHEMA}.warehouses ORDER BY name
    """))

    return {
        "productos": [dict(r) for r in productos.mappings().all()],
        "proveedores": [dict(r) for r in proveedores.mappings().all()],
        "categorias": [dict(r) for r in categorias.mappings().all()],
        "clientes": [dict(r) for r in clientes.mappings().all()],
        "sucursales": [dict(r) for r in sucursales.mappings().all()],
    }


@router.post("/run")
async def run_simulation(req: SimulationRequest, db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato"}

    # Build WHERE clause based on tipo
    where_clause = ""
    params = {"meses": req.meses}
    if req.tipo == "producto" and req.id_valor:
        where_clause = "AND sol.product_id = :id_val"
        params["id_val"] = int(req.id_valor)
    elif req.tipo == "proveedor" and req.id_valor:
        where_clause = "AND p.supplier_id = :id_val"
        params["id_val"] = int(req.id_valor)
    elif req.tipo == "categoria" and req.id_valor:
        where_clause = "AND p.category = :id_val"
        params["id_val"] = req.id_valor
    elif req.tipo == "cliente" and req.id_valor:
        where_clause = "AND so.customer_id = :id_val"
        params["id_val"] = int(req.id_valor)
    elif req.tipo == "sucursal" and req.id_valor:
        where_clause = "AND so.warehouse_id = :id_val"
        params["id_val"] = int(req.id_valor)

    r = await db.execute(text(f"""
        SELECT
            COUNT(DISTINCT so.order_id) AS pedidos,
            SUM(sol.qty) AS unidades,
            SUM(sol.qty * sol.list_price) AS venta_lista_mxn,
            SUM(sol.qty * sol.unit_price) AS venta_neta_mxn,
            SUM(sol.qty * sol.unit_cost) AS costo_total_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) AS margen_mxn,
            SUM(sol.qty * (sol.unit_price - sol.unit_cost)) /
                NULLIF(SUM(sol.qty * sol.unit_price), 0) * 100 AS margen_pct,
            AVG(sol.discount_pct) AS descuento_promedio,
            MAX(so.order_date) AS ultimo_pedido
        FROM {DB_SCHEMA}.sales_order_lines sol
        JOIN {DB_SCHEMA}.sales_orders so ON so.order_id = sol.order_id
        JOIN {DB_SCHEMA}.products p ON p.product_id = sol.product_id
        WHERE so.status != 'cancelled'
          AND so.order_date >= (SELECT MAX(order_date) FROM {DB_SCHEMA}.sales_orders)
                                - INTERVAL '1 month' * :meses
          {where_clause}
    """), params)
    base = r.mappings().fetchone()

    venta = float(base["venta_neta_mxn"] or 0)
    costo = float(base["costo_total_mxn"] or 0)
    margen = float(base["margen_mxn"] or 0)
    unidades = float(base["unidades"] or 0)

    # Apply simulation factors
    precio_factor = 1 + (req.nuevo_precio_pct or 0) / 100
    costo_factor = 1 + (req.nuevo_costo_pct or 0) / 100
    desc_impact = (req.nuevo_descuento_pct or 0) / 100 * venta
    vol_factor = 1 + (req.volumen_pct or 0) / 100

    sim_venta = (venta * precio_factor - desc_impact) * vol_factor
    sim_costo = costo * costo_factor * vol_factor
    sim_margen = sim_venta - sim_costo
    sim_margen_pct = sim_margen / sim_venta * 100 if sim_venta else 0

    # Ranges: conservative / expected / optimistic
    return {
        "base": {
            "pedidos": base["pedidos"],
            "unidades": int(unidades),
            "venta_neta_mxn": venta,
            "costo_total_mxn": costo,
            "margen_mxn": margen,
            "margen_pct": float(base["margen_pct"] or 0),
            "descuento_promedio": float(base["descuento_promedio"] or 0),
            "periodo_meses": req.meses,
            "ultimo_pedido": str(base["ultimo_pedido"])[:10] if base["ultimo_pedido"] else None,
        },
        "simulado": {
            "venta_neta_mxn": round(sim_venta, 2),
            "costo_total_mxn": round(sim_costo, 2),
            "margen_mxn": round(sim_margen, 2),
            "margen_pct": round(sim_margen_pct, 2),
            "delta_margen_mxn": round(sim_margen - margen, 2),
            "delta_margen_pct_puntos": round(sim_margen_pct - float(base["margen_pct"] or 0), 2),
        },
        "rangos": {
            "prudente": {"margen_mxn": round(sim_margen * 0.85, 2), "margen_pct": round(sim_margen_pct * 0.85 / sim_margen_pct * sim_margen_pct if sim_margen_pct else 0, 2)},
            "esperado": {"margen_mxn": round(sim_margen, 2), "margen_pct": round(sim_margen_pct, 2)},
            "exigente": {"margen_mxn": round(sim_margen * 1.15, 2), "margen_pct": round(sim_margen_pct * 1.15 / sim_margen_pct * sim_margen_pct if sim_margen_pct else 0, 2)},
        },
        "supuestos": {
            "cambio_precio_pct": req.nuevo_precio_pct or 0,
            "cambio_costo_pct": req.nuevo_costo_pct or 0,
            "descuento_adicional_pct": req.nuevo_descuento_pct or 0,
            "cambio_volumen_pct": req.volumen_pct or 0,
        },
        "formula": "margen_sim = (venta * factor_precio - impacto_descuento) * factor_volumen - costo * factor_costo * factor_volumen",
        "advertencia": "Proyección estimada. Supuestos editables. No es garantía de resultado.",
        "fuente": f"torvalia.sales_order_lines + sales_orders (últimos {req.meses} meses desde último dato)",
    }
