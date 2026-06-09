"""
app/api/v1/routers/comunicaciones.py — Endpoints de comunicaciones salientes (C-12).

Endpoints:
  POST /api/v1/comunicaciones/preview     → PreviewResponseSchema
  POST /api/v1/comunicaciones/            → {"lote_id": UUID}
  GET  /api/v1/comunicaciones/            → list[ComunicacionResponseSchema]
  PUT  /api/v1/comunicaciones/lotes/{lote_id}/aprobar  → {"afectados": int}
  PUT  /api/v1/comunicaciones/{id}/aprobar             → ComunicacionResponseSchema
  PUT  /api/v1/comunicaciones/{id}/cancelar            → ComunicacionResponseSchema

Guards:
  comunicacion:enviar  — preview, encolar, panel
  comunicacion:aprobar — aprobación lote e individual
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.comunicacion import (
    AprobacionIndividualSchema,
    AprobacionLoteSchema,
    ComunicacionCreateSchema,
    ComunicacionResponseSchema,
    PanelFiltrosSchema,
    PreviewRequestSchema,
    PreviewResponseSchema,
)
from app.services.comunicacion_service import ComunicacionService, InvalidStateTransitionError
from app.models.comunicacion import ComunicacionEstado

router = APIRouter(prefix="/api/v1/comunicaciones", tags=["comunicaciones"])


@router.post("/preview", response_model=PreviewResponseSchema)
async def preview(
    body: PreviewRequestSchema,
    _: None = Depends(require_permission("comunicacion:enviar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PreviewResponseSchema:
    """Genera previsualización del mensaje por alumno (RN-16). No persiste nada."""
    service = ComunicacionService(session, current_user.tenant_id)
    return await service.generar_preview(
        plantilla_asunto=body.plantilla.asunto,
        plantilla_cuerpo=body.plantilla.cuerpo,
        alumno_ids=body.alumno_ids,
        materia_id=body.materia_id,
    )


@router.post("/", response_model=dict[str, Any])
async def encolar(
    body: ComunicacionCreateSchema,
    _: None = Depends(require_permission("comunicacion:enviar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Encola N mensajes en estado Pendiente bajo el mismo lote_id."""
    service = ComunicacionService(session, current_user.tenant_id)
    lote_id = await service.encolar_lote(
        enviado_por_id=current_user.id,
        materia_id=body.materia_id,
        alumno_ids=body.alumno_ids,
        plantilla_asunto=body.plantilla.asunto,
        plantilla_cuerpo=body.plantilla.cuerpo,
    )
    await session.commit()
    return {"lote_id": str(lote_id)}


@router.get("/", response_model=list[ComunicacionResponseSchema])
async def panel(
    estado: ComunicacionEstado | None = Query(default=None),
    lote_id: uuid.UUID | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    desde: str | None = Query(default=None),
    hasta: str | None = Query(default=None),
    _: None = Depends(require_permission("comunicacion:enviar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ComunicacionResponseSchema]:
    """Panel de seguimiento de comunicaciones con filtros opcionales."""
    from datetime import datetime
    filtros = PanelFiltrosSchema(
        estado=estado,
        lote_id=lote_id,
        materia_id=materia_id,
        desde=datetime.fromisoformat(desde) if desde else None,
        hasta=datetime.fromisoformat(hasta) if hasta else None,
    )
    service = ComunicacionService(session, current_user.tenant_id)
    return await service.get_panel(filtros)


@router.put("/lotes/{lote_id}/aprobar", response_model=dict[str, Any])
async def aprobar_lote(
    lote_id: uuid.UUID,
    body: AprobacionLoteSchema,
    _: None = Depends(require_permission("comunicacion:aprobar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Aprueba o cancela todos los mensajes Pendiente de un lote (F3.3 / RN-17)."""
    service = ComunicacionService(session, current_user.tenant_id)
    try:
        afectados = await service.aprobar_lote(lote_id, body.accion)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await session.commit()
    return {"afectados": afectados, "accion": body.accion}


@router.put("/{comunicacion_id}/aprobar", response_model=ComunicacionResponseSchema)
async def aprobar_individual(
    comunicacion_id: uuid.UUID,
    body: AprobacionIndividualSchema,
    _: None = Depends(require_permission("comunicacion:aprobar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ComunicacionResponseSchema:
    """Aprueba una comunicación individual (accion=aprobar pasa a Enviando)."""
    service = ComunicacionService(session, current_user.tenant_id)
    try:
        c = await service.gestionar_individual(comunicacion_id, body.accion)
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await session.commit()
    return ComunicacionResponseSchema.model_validate(c)


@router.put("/{comunicacion_id}/cancelar", response_model=ComunicacionResponseSchema)
async def cancelar_individual(
    comunicacion_id: uuid.UUID,
    _: None = Depends(require_permission("comunicacion:aprobar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ComunicacionResponseSchema:
    """Cancela una comunicación individual (Pendiente → Cancelado)."""
    service = ComunicacionService(session, current_user.tenant_id)
    try:
        c = await service.gestionar_individual(comunicacion_id, "cancelar")
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await session.commit()
    return ComunicacionResponseSchema.model_validate(c)
