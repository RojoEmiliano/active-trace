"""
app/api/v1/routers/equipos.py — Endpoints de gestión de equipos docentes (C-08).

Endpoints:
  GET  /api/v1/equipos/mis-asignaciones   → asignaciones propias (solo auth)
  GET  /api/v1/equipos/                   → listar con filtros (equipos:asignar)
  POST /api/v1/equipos/masiva             → asignación masiva (equipos:asignar)
  POST /api/v1/equipos/clonar             → clonar entre cohortes (equipos:asignar)
  PATCH /api/v1/equipos/vigencia          → vigencia en bloque (equipos:asignar)
  GET  /api/v1/equipos/exportar           → CSV streaming (equipos:asignar)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.asignacion import AsignacionRead
from app.schemas.equipo import (
    EquipoAsignacionMasivaInput,
    EquipoClonarInput,
    EquipoVigenciaInput,
    EquipoVigenciaResponse,
)
from app.services.equipo_service import EquipoService

router = APIRouter(prefix="/api/v1/equipos", tags=["equipos"])


@router.get("/mis-asignaciones", response_model=list[AsignacionRead])
async def mis_asignaciones(
    vigentes_only: bool = Query(default=False),
    materia_id: uuid.UUID | None = Query(default=None),
    rol_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionRead]:
    service = EquipoService(session, current_user.tenant_id)
    asignaciones = await service.mis_asignaciones(
        usuario_id=current_user.id,
        vigentes_only=vigentes_only,
        materia_id=materia_id,
        rol_id=rol_id,
        carrera_id=carrera_id,
        cohorte_id=cohorte_id,
    )
    return [AsignacionRead.model_validate(a) for a in asignaciones]


@router.get("/", response_model=list[AsignacionRead])
async def listar_equipo(
    rol_id: uuid.UUID | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    usuario_id: uuid.UUID | None = Query(default=None),
    vigentes_only: bool = Query(default=False),
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionRead]:
    service = EquipoService(session, current_user.tenant_id)
    asignaciones = await service.listar(
        rol_id=rol_id,
        materia_id=materia_id,
        carrera_id=carrera_id,
        cohorte_id=cohorte_id,
        usuario_id=usuario_id,
        vigentes_only=vigentes_only,
    )
    return [AsignacionRead.model_validate(a) for a in asignaciones]


@router.post("/masiva", response_model=list[AsignacionRead], status_code=201)
async def asignar_masiva(
    body: EquipoAsignacionMasivaInput,
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionRead]:
    service = EquipoService(session, current_user.tenant_id)
    asignaciones = await service.asignar_masiva(body, actor_id=current_user.id)
    await session.commit()
    for a in asignaciones:
        await session.refresh(a)
    return [AsignacionRead.model_validate(a) for a in asignaciones]


@router.post("/clonar", response_model=list[AsignacionRead], status_code=201)
async def clonar_equipo(
    body: EquipoClonarInput,
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionRead]:
    service = EquipoService(session, current_user.tenant_id)
    clonadas = await service.clonar(body, actor_id=current_user.id)
    await session.commit()
    for a in clonadas:
        await session.refresh(a)
    return [AsignacionRead.model_validate(a) for a in clonadas]


@router.patch("/vigencia", response_model=EquipoVigenciaResponse)
async def modificar_vigencia(
    body: EquipoVigenciaInput,
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> EquipoVigenciaResponse:
    service = EquipoService(session, current_user.tenant_id)
    resultado = await service.modificar_vigencia(body, actor_id=current_user.id)
    await session.commit()
    return EquipoVigenciaResponse(**resultado)


@router.get("/exportar")
async def exportar_equipo(
    materia_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    service = EquipoService(session, current_user.tenant_id)
    generator = await service.exportar_csv(
        materia_id=materia_id,
        carrera_id=carrera_id,
        cohorte_id=cohorte_id,
    )
    filename = f"equipo-{cohorte_id or 'tenant'}.csv"
    return StreamingResponse(
        generator,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
