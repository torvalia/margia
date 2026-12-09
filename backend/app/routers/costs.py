"""
/api/costs — cost increase detection and flow.
POL-FIN-004 §2.2–§2.3: threshold, notice days, list review days.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from app import policy as pol
from datetime import date, timedelta
import math

router = APIRouter(prefix="/api/costs", tags=["costs"])

BUSINESS_DAYS_TABLE = []  # Simplified: treat all weekdays as business days


def _business_days_since(start_date):
    """Count business days from start_date to today."""
    if not start_date:
        return None
    today = date.today()
    if isinstance(start_date, str):
        try:
            start_date = date.fromisoformat(start_date[:10])
        except Exception:
            return None
    count = 0
    current = start_date
    while current < today:
        if current.weekday() < 5:
            count += 1
        current += timedelta(days=1)
    return count


async def _find_cost_table(db):
    candidates = ["alzas_costo","costos_proveedor","costo_historico","cost_history","supplier_costs","proveedores_costo","costos"]
    r = await db.execute(text("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    return row[0] if row else None


def _find(cols, keywords):
    for c in cols:
        if any(k in c.lower() for k in keywords):
            return c
    return None


@router.get("")
async def get_cost_increases(db: AsyncSession = Depends(get_db)):
    if db is None:
        return {"error": "sin_dato"}

    tname = await _find_cost_table(db)
    if not tname:
        return {"error": "sin_dato", "message": "No se encontró tabla de alzas de costo"}

    r = await db.execute(text("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=:t"), {"t": tname})
    cols = [c[0] for c in r.fetchall()]

    pct_col = _find(cols, ["pct","porcentaje","incremento","aumento","increase"])
    prod_col = _find(cols, ["producto","product","sku","articulo"])
    supplier_col = _find(cols, ["proveedor","supplier"])
    date_col = _find(cols, ["fecha","date"])
    old_cost_col = _find(cols, ["costo_anterior","old_cost","costo_prev"])
    new_cost_col = _find(cols, ["costo_nuevo","new_cost","costo_actual"])
    contract_col = _find(cols, ["contrato","contract","precio_fijo","fixed"])
    absorbed_col = _find(cols, ["absorbido","absorbed","costo_absorbido"])

    if not pct_col and not (old_cost_col and new_cost_col):
        return {"error": "sin_dato", "message": f"No se encontraron columnas de incremento en '{tname}'"}

    pct_expr = f'"{pct_col}"::numeric' if pct_col else f'(("{new_cost_col}"::numeric - "{old_cost_col}"::numeric) / NULLIF("{old_cost_col}"::numeric,0)) * 100'

    try:
        q = f"""
            SELECT
                COALESCE("{prod_col}"::text,'Sin producto') as producto,
                COALESCE("{supplier_col}"::text,'Sin proveedor') as proveedor,
                ROUND(({pct_expr})::numeric,2) as incremento_pct,
                "{date_col}" as fecha_alza,
                {'"' + old_cost_col + '"::numeric' if old_cost_col else 'NULL'} as costo_anterior,
                {'"' + new_cost_col + '"::numeric' if new_cost_col else 'NULL'} as costo_nuevo,
                {'"' + contract_col + '"' if contract_col else 'NULL'} as tiene_contrato,
                {'"' + absorbed_col + '"::numeric' if absorbed_col else 'NULL'} as costo_absorbido
            FROM "{tname}"
            WHERE ({pct_expr})::numeric >= {pol.COST_INCREASE_THRESHOLD_PCT}
            ORDER BY ({pct_expr})::numeric DESC
            LIMIT 100
        """ if date_col else f"""
            SELECT
                COALESCE("{prod_col}"::text,'Sin producto'),
                COALESCE("{supplier_col}"::text,'Sin proveedor'),
                ROUND(({pct_expr})::numeric,2),
                NULL, NULL, NULL, NULL, NULL
            FROM "{tname}"
            WHERE ({pct_expr})::numeric >= {pol.COST_INCREASE_THRESHOLD_PCT}
            ORDER BY ({pct_expr})::numeric DESC LIMIT 100
        """
        r2 = await db.execute(text(q))
        rows = r2.fetchall()

        results = []
        today = date.today()
        for row in rows:
            prod, supp, inc_pct, fecha, c_old, c_new, contrato, absorbido = row
            inc_pct = float(inc_pct or 0)
            severity = pol.get_severity(inc_pct)
            bdays = _business_days_since(fecha) if fecha else None
            calendar_days = (today - fecha.date() if hasattr(fecha, 'date') else today - date.fromisoformat(str(fecha)[:10])) if fecha else None
            notice_overdue = bdays > pol.NOTICE_BUSINESS_DAYS if bdays is not None else None
            review_overdue = calendar_days.days > pol.LIST_REVIEW_DAYS if calendar_days else None

            # Proposed list price: cost / (1 - margin_floor/100)
            proposed_price = None
            if c_new:
                try:
                    proposed_price = round(float(c_new) / (1 - pol.MARGIN_FLOOR_PCT / 100), 2)
                except Exception:
                    pass

            results.append({
                "producto": prod,
                "proveedor": supp,
                "incremento_pct": inc_pct,
                "fecha_alza": str(fecha)[:10] if fecha else None,
                "costo_anterior_mxn": float(c_old) if c_old else None,
                "costo_nuevo_mxn": float(c_new) if c_new else None,
                "costo_absorbido_mxn": float(absorbido) if absorbido else None,
                "tiene_contrato": bool(contrato) if contrato is not None else None,
                "severidad": severity["label"],
                "severidad_color": severity["color"],
                "severidad_ref": severity["ref"],
                "dias_habiles_transcurridos": bdays,
                "plazo_aviso_dias_habiles": pol.NOTICE_BUSINESS_DAYS,
                "aviso_vencido": notice_overdue,
                "dias_calendario_transcurridos": calendar_days.days if calendar_days else None,
                "plazo_revision_lista_dias": pol.LIST_REVIEW_DAYS,
                "revision_lista_vencida": review_overdue,
                "precio_lista_propuesto_mxn": proposed_price,
                "formula_precio_propuesto": f"costo_nuevo / (1 - {pol.MARGIN_FLOOR_PCT}%) — POL-FIN-004 §2.1",
                "currency": "MXN",
            })

        return {
            "table": tname,
            "policy_ref": "§2.2 / §2.3",
            "policy_version": pol.POLICY_VERSION,
            "threshold_pct": pol.COST_INCREASE_THRESHOLD_PCT,
            "notice_business_days": pol.NOTICE_BUSINESS_DAYS,
            "list_review_days": pol.LIST_REVIEW_DAYS,
            "data": results,
        }
    except Exception as e:
        return {"error": str(e), "table": tname}
