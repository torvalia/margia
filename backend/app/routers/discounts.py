"""
/api/discounts — unapproved discount detection.
Compares against POL-FIN-004 §3 approval levels.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db
from app import policy as pol

router = APIRouter(prefix="/api/discounts", tags=["discounts"])

DB_SCHEMA = "torvalia"


async def _find_discount_table(db):
    candidates = ["descuentos","discounts","aprobaciones_descuento","discount_approvals","pedidos","ventas","orders","sales","sales_order_lines","order_lines"]
    r = await db.execute(text(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='{DB_SCHEMA}' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    return row[0] if row else None


async def _get_columns(db, table):
    r = await db.execute(text(f"SELECT column_name FROM information_schema.columns WHERE table_schema='{DB_SCHEMA}' AND table_name=:t"), {"t": table})
    return [c[0] for c in r.fetchall()]


def _find(cols, keywords):
    for c in cols:
        if any(k in c.lower() for k in keywords):
            return c
    return None


@router.get("")
async def get_discounts(
    exclude_cancelled: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    if db is None:
        return {"error": "sin_dato"}

    tname = await _find_discount_table(db)
    if not tname:
        return {"error": "sin_dato", "message": "No se encontró tabla de descuentos o pedidos", "schema_searched": DB_SCHEMA}

    cols = await _get_columns(db, tname)
    disc_col = _find(cols, ["descuento","discount","dto","discount_pct"])
    approval_col = _find(cols, ["aprobado","approved","aprobacion","approval","approved_by"])
    vendor_col = _find(cols, ["vendedor","vendor","seller","sales_rep","rep_name"])
    date_col = _find(cols, ["fecha","date","order_date","created_at"])
    price_col = _find(cols, ["precio","price","total","importe","unit_price","revenue","line_total"])
    status_col = _find(cols, ["estado","status","estatus","cancelado","cancelled"])

    if not disc_col:
        return {"error": "sin_dato", "message": f"Columna de descuento no encontrada en '{tname}'", "columns_found": cols}

    cancelled_filter = ""
    if exclude_cancelled and status_col:
        cancelled_filter = f'AND LOWER("{status_col}"::text) NOT IN (\'cancelado\',\'cancelled\',\'cancel\')'

    approval_check = f'AND ("{approval_col}" IS NULL OR "{approval_col}"::text IN (\'f\',\'false\',\'0\',\'no\',\'pendiente\'))' if approval_col else ""

    try:
        date_range = "SELECT NULL::date, NULL::date"
        if date_col:
            date_range = f'SELECT MIN("{date_col}"), MAX("{date_col}") FROM {DB_SCHEMA}."{tname}"'
        dr = await db.execute(text(date_range))
        d_from, d_to = dr.fetchone()

        date_expr = f'"{date_col}"' if date_col else "NULL"
        approval_expr = f'"{approval_col}"' if approval_col else "NULL"
        vendor_expr = f'COALESCE("{vendor_col}"::text,\'Sin vendedor\') as vendedor' if vendor_col else "'Sin vendedor' as vendedor"
        price_expr = f'COALESCE("{price_col}"::numeric,0)' if price_col else "0"

        q = f"""
            SELECT
                {vendor_expr},
                "{disc_col}"::numeric as descuento_pct,
                {price_expr} as importe,
                {date_expr} as fecha,
                {approval_expr} as aprobado
            FROM {DB_SCHEMA}."{tname}"
            WHERE "{disc_col}"::numeric > 0
              {approval_check}
              {cancelled_filter}
            ORDER BY "{disc_col}"::numeric DESC
            LIMIT 500
        """
        r = await db.execute(text(q))
        rows = r.fetchall()

        results = []
        for row in rows:
            vendor, disc_pct, importe, fecha, aprobado = row
            disc_pct = float(disc_pct or 0)
            level = pol.get_discount_level(disc_pct)
            excess = max(0, disc_pct - pol.DISCOUNT_LEVELS[0]["max_pct"])
            results.append({
                "vendedor": vendor,
                "descuento_pct": disc_pct,
                "importe_mxn": float(importe),
                "fecha": str(fecha)[:10] if fecha else None,
                "aprobado": aprobado,
                "nivel_requerido": level["role"],
                "nivel_ref": level["ref"],
                "exceso_sobre_tope_pct": round(excess, 2),
                "requiere_escalamiento": disc_pct > pol.DISCOUNT_LEVELS[0]["max_pct"],
            })

        monthly = {}
        for item in results:
            if item["fecha"]:
                mes = item["fecha"][:7]
                monthly.setdefault(mes, {"mes": mes, "count": 0, "importe_mxn": 0})
                monthly[mes]["count"] += 1
                monthly[mes]["importe_mxn"] += item["importe_mxn"]

        return {
            "table": tname,
            "schema": DB_SCHEMA,
            "date_from": str(d_from) if d_from else None,
            "date_to": str(d_to) if d_to else None,
            "currency": "MXN",
            "exclude_cancelled": exclude_cancelled,
            "policy_ref": "§3",
            "policy_version": pol.POLICY_VERSION,
            "discount_levels": pol.DISCOUNT_LEVELS,
            "data": results,
            "monthly_timeline": sorted(monthly.values(), key=lambda x: x["mes"]),
        }
    except Exception as e:
        return {"error": str(e), "table": tname, "schema": DB_SCHEMA}
