"""
app/api/v1/routers/umbral.py — Endpoints de UmbralMateria (C-10).

Endpoints:
  GET  /api/v1/umbral/?asignacion_id=<id>  → UmbralMateriaRead (o defaults) 200
  POST /api/v1/umbral/                     → UmbralMateriaRead 201
  PUT  /api/v1/umbral/{id}                 → UmbralMateriaRead 200
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.umbral import UmbralMateriaCreate, UmbralMateriaRead, UmbralMateriaUpdate
from app.services.umbral_service import UmbralService

router = APIRouter(prefix="/api/v1/umbral", tags=["umbral"])


@router.get("/", response_model=UmbralMateriaRead)
async def get_umbral(
    asignacion_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("calificaciones:importar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UmbralMateriaRead:
    service = UmbralService(session, current_user.tenant_id)
    umbral = await service.get_or_default(asignacion_id)
    if umbral.id is None:
        return UmbralMateriaRead(
            id=uuid.UUID(int=0),
            asignacion_id=asignacion_id,
            materia_id=uuid.UUID(int=0),
            umbral_pct=umbral.umbral_pct,
            valores_aprobatorios=umbral.valores_aprobatorios,
        )
    return UmbralMateriaRead.model_validate(umbral)


@router.post("/", response_model=UmbralMateriaRead, status_code=201)
async def crear_umbral(
    body: UmbralMateriaCreate,
    _: None = Depends(require_permission("calificaciones:importar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UmbralMateriaRead:
    service = UmbralService(session, current_user.tenant_id)
    umbral = await service.crear(
        asignacion_id=body.asignacion_id,
        materia_id=body.materia_id,
        umbral_pct=body.umbral_pct,
        valores_aprobatorios=body.valores_aprobatorios,
    )
    await session.commit()
    await session.refresh(umbral)
    return UmbralMateriaRead.model_validate(umbral)


@router.put("/{umbral_id}", response_model=UmbralMateriaRead)
async def actualizar_umbral(
    umbral_id: uuid.UUID,
    body: UmbralMateriaUpdate,
    _: None = Depends(require_permission("calificaciones:importar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UmbralMateriaRead:
    service = UmbralService(session, current_user.tenant_id)
    umbral = await service.actualizar(umbral_id, body.umbral_pct, body.valores_aprobatorios)
    await session.commit()
    await session.refresh(umbral)
    return UmbralMateriaRead.model_validate(umbral)
