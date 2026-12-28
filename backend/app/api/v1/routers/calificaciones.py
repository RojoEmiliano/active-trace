"""
app/api/v1/routers/calificaciones.py — Endpoints de calificaciones (C-10).

Endpoints:
  POST /api/v1/calificaciones/importar?confirmar=false  → preview 200
  POST /api/v1/calificaciones/importar?confirmar=true   → 201 CalificacionCargarResponse
  POST /api/v1/calificaciones/importar-finalizacion     → list[FinalizacionItem] 200
  GET  /api/v1/calificaciones/                          → list[CalificacionRead] 200
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.calificacion import (
    CalificacionCargarInput,
    CalificacionCargarResponse,
    CalificacionPreview,
    CalificacionRead,
    FinalizacionItem,
)
from app.services.calificacion_service import CalificacionService

router = APIRouter(prefix="/api/v1/calificaciones", tags=["calificaciones"])


@router.post("/importar")
async def importar_calificaciones(
    file: UploadFile,
    response: Response,
    materia_id: uuid.UUID = Query(...),
    asignacion_id: uuid.UUID = Query(...),
    confirmar: bool = Query(default=False),
    actividades: list[str] = Query(default=[]),
    _: None = Depends(require_permission("calificaciones:importar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CalificacionPreview | CalificacionCargarResponse:
    file_bytes = await file.read()
    filename = file.filename or "upload"
    service = CalificacionService(session, current_user.tenant_id)

    if not confirmar:
        try:
            preview = await service.preview(file_bytes, filename)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return CalificacionPreview(**preview)

    count = await service.cargar(
        materia_id=materia_id,
        asignacion_id=asignacion_id,
        file_bytes=file_bytes,
        filename=filename,
        actividades_seleccionadas=actividades,
        actor_id=current_user.id,
    )
    await session.commit()
    response.status_code = 201
    return CalificacionCargarResponse(importadas=count)


@router.post("/importar-finalizacion", response_model=list[FinalizacionItem])
async def importar_finalizacion(
    file: UploadFile,
    materia_id: uuid.UUID = Query(...),
    asignacion_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("calificaciones:importar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[FinalizacionItem]:
    file_bytes = await file.read()
    filename = file.filename or "upload"
    service = CalificacionService(session, current_user.tenant_id)
    pendientes = await service.importar_finalizacion(materia_id, asignacion_id, file_bytes, filename)
    return [FinalizacionItem(**p) for p in pendientes]


@router.get("/", response_model=list[CalificacionRead])
async def listar_calificaciones(
    materia_id: uuid.UUID = Query(...),
    asignacion_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("calificaciones:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[CalificacionRead]:
    service = CalificacionService(session, current_user.tenant_id)
    calificaciones = await service.listar(materia_id, asignacion_id)
    return [CalificacionRead.model_validate(c) for c in calificaciones]
