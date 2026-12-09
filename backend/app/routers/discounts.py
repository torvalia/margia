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


async def _find_discount_table(db):
    candidates = ["descuentos","discounts","aprobaciones_descuento","discount_approvals","pedidos","ventas","orders","sales"]
    r = await db.execute(text("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public' AND table_type='BASE TABLE' AND table_name=ANY(:c) LIMIT 1
    """), {"c": candidates})
    row = r.fetchone()
    return row[0] if row else None


async def _get_columns(db, table):
    r = await db.execute(text("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=:t"), {"t": table})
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
        return {"error": "sin_dato", "message": "No se encontró tabla de descuentos o pedidos"}

    cols = await _get_columns(db, tname)
    disc_col = _find(cols, ["descuento","discount","dto"])
    approval_col = _find(cols, ["aprobado","approved","aprobacion","approval"])
    vendor_col = _find(cols, ["vendedor","vendor","seller"])
    date_col = _find(cols, ["fecha","date"])
    price_col = _find(cols, ["precio","price","total","importe"])
    status_col = _find(cols, ["estado","status","estatus","cancelado","cancelled"])

    if not disc_col:
        return {"error": "sin_dato", "message": f"Columna de descuento no encontrada en '{tname}'"}

    cancelled_filter = ""
    if exclude_cancelled and status_col:
        cancelled_filter = f'AND LOWER("{status_col}"::text) NOT IN (\'cancelado\',\'cancelled\',\'cancel\')'

    approval_check = f'AND ("{approval_col}" IS NULL OR "{approval_col}"::text IN (\'f\',\'false\',\'0\',\'no\',\'pendiente\'))' if approval_col else ""

    try:
        date_range = "SELECT NULL::date, NULL::date"
        if date_col:
            date_range = f'SELECT MIN("{date_col}"), MAX("{date_col}") FROM "{tname}"'
        dr = await db.execute(text(date_range))
        d_from, d_to = dr.fetchone()

        q = f"""
            SELECT
                COALESCE("{vendor_col}"::text,'Sin vendedor') as vendedor,
                "{disc_col}"::numeric as descuento_pct,
                COALESCE("{price_col}"::numeric,0) as importe,
                {"\"" + date_col + "\"" if date_col else "NULL"} as fecha,
                {"\"" + approval_col + "\"" if approval_col else "NULL"} as aprobado
            FROM "{tname}"
            WHERE "{disc_col}"::numeric > 0
              {approval_check}
              {cancelled_filter}
            ORDER BY "{disc_col}"::numeric DESC
            LIMIT 200
        """ if vendor_col else f"""
            SELECT
                'Sin vendedor' as vendedor,
                "{disc_col}"::numeric as descuento_pct,
                COALESCE("{price_col}"::numeric,0) as importe,
                {"\"" + date_col + "\"" if date_col else "NULL"} as fecha,
                NULL as aprobado
            FROM "{tname}"
            WHERE "{disc_col}"::numeric > 0
              {cancelled_filter}
            ORDER BY "{disc_col}"::numeric DESC
            LIMIT 200
        """
        r = await db.execute(text(q))
        rows = r.fetchall()

        results = []
        for row in rows:
            vendor, disc_pct, importe, fecha, aprobado = row
            disc_pct = float(disc_pct or 0)
            level = pol.get_discount_level(disc_pct)
            max_allowed = pol.DISCOUNT_LEVELS[0]["max_pct"]  # Vendedor level
            if approval_col:
                max_allowed = pol.DISCOUNT_LEVELS[0]["max_pct"]
            excess = max(0, disc_pct - pol.DISCOUNT_LEVELS[0]["max_pct"])
            results.append({
                "vendedor": vendor,
                "descuento_pct": disc_pct,
                "importe_mxn": float(importe),
                "fecha": str(fecha) if fecha else None,
                "aprobado": aprobado,
                "nivel_requerido": level["role"],
                "nivel_ref": level["ref"],
                "exceso_sobre_tope_pct": round(excess, 2),
                "requiere_escalamiento": disc_pct > pol.DISCOUNT_LEVELS[0]["max_pct"],
            })

        # Monthly timeline
        monthly = {}
        for item in results:
            if item["fecha"]:
                mes = item["fecha"][:7]
                monthly.setdefault(mes, {"mes": mes, "count": 0, "importe_mxn": 0})
                monthly[mes]["count"] += 1
                monthly[mes]["importe_mxn"] += item["importe_mxn"]

        return {
            "table": tname,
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
        return {"error": str(e), "table": tname}
