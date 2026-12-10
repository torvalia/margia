"""
/api/drafts — draft management and approval flow.
Nothing is sent automatically; all actions produce drafts for human review.
Drafts are stored in-memory (read-only DB; no persistence).
"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, Literal
from datetime import datetime
import uuid

router = APIRouter(prefix="/api/drafts", tags=["drafts"])

_drafts: dict[str, dict] = {}

ROLES_ALLOWED = {
    "approve": ["Gerente Comercial", "Director Comercial", "Finanzas"],
    "reject": ["Gerente Comercial", "Director Comercial", "Finanzas"],
    "create": ["Analista", "Gerente Comercial", "Finanzas"],
}


class DraftCreate(BaseModel):
    type: Literal["aviso_alza_costo", "solicitud_descuento", "reporte", "revision", "otro"]
    title: str
    body: str
    related_entity: Optional[str] = None
    created_by: str = "Analista"
    role: str = "Analista"


class DraftAction(BaseModel):
    action: Literal["approve", "reject", "mark_review"]
    actor: str
    role: str
    comment: Optional[str] = None


@router.get("")
async def list_drafts(status: Optional[str] = Query(None)):
    all_drafts = list(_drafts.values())
    if status:
        all_drafts = [d for d in all_drafts if d["status"] == status]
    return {"drafts": sorted(all_drafts, key=lambda d: d["created_at"], reverse=True)}


@router.post("")
async def create_draft(draft: DraftCreate):
    if draft.role not in ROLES_ALLOWED["create"]:
        return {"error": f"Rol '{draft.role}' no tiene permiso para crear borradores"}
    did = str(uuid.uuid4())[:8]
    now = datetime.utcnow().isoformat()
    _drafts[did] = {
        "id": did,
        "type": draft.type,
        "title": draft.title,
        "body": draft.body,
        "related_entity": draft.related_entity,
        "created_by": draft.created_by,
        "created_at": now,
        "status": "borrador",
        "history": [{"at": now, "action": "created", "actor": draft.created_by, "role": draft.role, "comment": None}],
        "note": "Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.",
    }
    return {"id": did, "draft": _drafts[did]}


@router.get("/{did}")
async def get_draft(did: str):
    if did not in _drafts:
        return {"error": "sin_dato"}
    return {"draft": _drafts[did]}


@router.post("/{did}/action")
async def act_on_draft(did: str, action: DraftAction):
    if did not in _drafts:
        return {"error": "sin_dato"}
    draft = _drafts[did]

    if action.action in ("approve", "reject") and action.role not in ROLES_ALLOWED[action.action]:
        return {"error": f"Rol '{action.role}' no puede {action.action} borradores. Requiere: {ROLES_ALLOWED[action.action]}"}

    now = datetime.utcnow().isoformat()
    new_status = {
        "approve": "aprobado",
        "reject": "rechazado",
        "mark_review": "en_revision",
    }[action.action]

    draft["status"] = new_status
    draft["history"].append({
        "at": now,
        "action": action.action,
        "actor": action.actor,
        "role": action.role,
        "comment": action.comment,
    })
    return {"draft": draft}


@router.get("/audit/log")
async def audit_log():
    log = []
    for draft in _drafts.values():
        for entry in draft["history"]:
            log.append({**entry, "draft_id": draft["id"], "draft_title": draft["title"]})
    return {"log": sorted(log, key=lambda e: e["at"], reverse=True)}
