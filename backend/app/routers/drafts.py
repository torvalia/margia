"""
/api/drafts — borradores generados por la app.
En memoria (no persiste en BD — solo lectura). Genera borradores de aviso de alza de costo
y solicitudes de aprobación de descuento.
Schema de consulta: torvalia.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.database import get_db, DB_SCHEMA
from pydantic import BaseModel
from typing import Optional
from datetime import date

router = APIRouter(prefix="/api/drafts", tags=["drafts"])

# In-memory store (resets on restart — by design, solo lectura)
_drafts: list[dict] = []
_next_id = 1


class DraftRequest(BaseModel):
    tipo: str  # "aviso_alza_costo" | "solicitud_aprobacion_descuento" | "revision"
    referencia_id: Optional[str] = None
    notas: Optional[str] = None


@router.get("")
async def list_drafts():
    return {"drafts": _drafts, "total": len(_drafts),
            "advertencia": "Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía."}


@router.post("/aviso-alza-costo")
async def create_cost_increase_draft(req: DraftRequest, db: AsyncSession = Depends(get_db)):
    global _next_id
    if db is None:
        return {"error": "sin_dato"}

    producto_id = req.referencia_id
    texto = f"""BORRADOR — AVISO DE ALZA DE COSTO
Fecha: {date.today().isoformat()}
Producto ID: {producto_id or "N/D"}

Estimado cliente,

Le informamos que hemos registrado un alza en el costo del producto referenciado, conforme a lo establecido en POL-FIN-004 v3.2 §2.3. En consecuencia, procederemos a revisar el precio de lista en un plazo de 30 días naturales.

Le notificamos con al menos 5 días hábiles de anticipación, según lo estipulado en nuestra política comercial.

Le invitamos a contactar a su ejecutivo de cuenta para revisar alternativas o condiciones especiales.

Notas adicionales: {req.notas or "(sin notas)"}

[REVISAR ANTES DE ENVIAR — BORRADOR GENERADO POR MARGIA]
"""
    draft = {
        "id": _next_id,
        "tipo": "aviso_alza_costo",
        "referencia_id": producto_id,
        "estado": "borrador",
        "fecha_creacion": date.today().isoformat(),
        "texto": texto,
        "advertencia": "Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.",
    }
    _drafts.append(draft)
    _next_id += 1
    return draft


@router.post("/solicitud-aprobacion")
async def create_approval_draft(req: DraftRequest, db: AsyncSession = Depends(get_db)):
    global _next_id
    texto = f"""BORRADOR — SOLICITUD DE APROBACIÓN DE DESCUENTO
Fecha: {date.today().isoformat()}
Pedido/Referencia: {req.referencia_id or "N/D"}

Solicito la aprobación del descuento aplicado en el pedido referenciado, conforme a POL-FIN-004 v3.2 §2.2.

Justificación: {req.notas or "(pendiente de completar)"}

Este borrador requiere revisión de Finanzas y de la Dirección Comercial antes de ser enviado.

[REVISAR ANTES DE ENVIAR — BORRADOR GENERADO POR MARGIA]
"""
    draft = {
        "id": _next_id,
        "tipo": "solicitud_aprobacion_descuento",
        "referencia_id": req.referencia_id,
        "estado": "borrador",
        "fecha_creacion": date.today().isoformat(),
        "texto": texto,
        "advertencia": "Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.",
    }
    _drafts.append(draft)
    _next_id += 1
    return draft
