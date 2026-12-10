"""
/api/drafts — borradores generados por la app.
En memoria (no persiste — solo lectura de BD).

GET  /api/drafts
POST /api/drafts                  — crear borrador
POST /api/drafts/{id}/action      — aprobar, rechazar, marcar revisión
GET  /api/drafts/audit/log        — bitácora de acciones
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid

router = APIRouter(prefix="/api/drafts", tags=["drafts"])

_drafts: dict[str, dict] = {}
_audit_log: list[dict] = []


class DraftCreate(BaseModel):
    type: str
    title: str
    body: str
    created_by: Optional[str] = "Analista"
    role: Optional[str] = "Analista"
    related_entity: Optional[str] = None
    note: Optional[str] = None


class DraftAction(BaseModel):
    action: str   # approve | reject | mark_review
    actor: str
    role: str
    comment: Optional[str] = None


@router.get("")
async def list_drafts(status: Optional[str] = None):
    drafts = list(_drafts.values())
    if status:
        drafts = [d for d in drafts if d["status"] == status]
    drafts.sort(key=lambda d: d["created_at"], reverse=True)
    return {
        "drafts": drafts,
        "total": len(drafts),
        "advertencia": "Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.",
    }


@router.post("")
async def create_draft(body: DraftCreate):
    did = str(uuid.uuid4())[:8]
    draft = {
        "id": did,
        "type": body.type,
        "title": body.title,
        "body": body.body,
        "status": "borrador",
        "created_by": body.created_by or "Analista",
        "role": body.role or "Analista",
        "related_entity": body.related_entity,
        "note": body.note or "Borrador generado por la app. Revísalo antes de usarlo; la app no lo envía.",
        "created_at": datetime.now().isoformat(),
        "history": [],
    }
    _drafts[did] = draft
    return draft


@router.post("/{draft_id}/action")
async def draft_action(draft_id: str, body: DraftAction):
    if draft_id not in _drafts:
        return {"error": "sin_dato", "message": f"Borrador '{draft_id}' no encontrado"}

    draft = _drafts[draft_id]
    action_map = {
        "approve": "aprobado",
        "reject": "rechazado",
        "mark_review": "en_revision",
    }
    new_status = action_map.get(body.action, body.action)
    draft["status"] = new_status

    entry = {
        "at": datetime.now().isoformat(),
        "action": body.action,
        "actor": body.actor,
        "role": body.role,
        "comment": body.comment,
        "draft_title": draft["title"],
        "draft_id": draft_id,
    }
    draft["history"].append(entry)
    _audit_log.append(entry)

    return draft


@router.get("/audit/log")
async def audit_log():
    return {
        "log": list(reversed(_audit_log)),
        "total": len(_audit_log),
    }
