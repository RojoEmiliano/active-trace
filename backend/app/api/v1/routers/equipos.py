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
from app.schemas.asignacion import AsignacionConNombres, AsignacionRead
from app.schemas.equipo import (
    EquipoAsignacionMasivaInput,
    EquipoClonarInput,
    EquipoVigenciaInput,
    EquipoVigenciaResponse,
)
from app.repositories.asignacion_repo import AsignacionRepository
from app.services.equipo_service import EquipoService

router = APIRouter(prefix="/api/v1/equipos", tags=["equipos"])


@router.get("/mis-asignaciones", response_model=list[AsignacionConNombres])
async def mis_asignaciones(
    vigentes_only: bool = Query(default=False),
    materia_id: uuid.UUID | None = Query(default=None),
    rol_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    cohorte_id: uuid.UUID | None = Query(default=None),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionConNombres]:
    repo = AsignacionRepository(session, current_user.tenant_id)
    rows = await repo.list_con_nombres(
        usuario_id=current_user.id,
        materia_id=materia_id,
        rol_id=rol_id,
        carrera_id=carrera_id,
        vigentes_only=vigentes_only,
    )
    result = []
    for row in rows:
        a = row.asignacion
        result.append(AsignacionConNombres(
            id=a.id,
            tenant_id=a.tenant_id,
            usuario_id=a.usuario_id,
            usuario_nombre=row.usuario_nombre or "",
            usuario_apellidos=row.usuario_apellidos or "",
            rol_id=a.rol_id,
            rol_nombre=row.rol_nombre,
            desde=a.desde,
            hasta=a.hasta,
            materia_id=a.materia_id,
            materia_nombre=row.materia_nombre,
            carrera_id=a.carrera_id,
            cohorte_id=a.cohorte_id,
            comisiones=a.comisiones,
            responsable_id=a.responsable_id,
            estado_vigencia=a.estado_vigencia,
            created_at=a.created_at,
            updated_at=a.updated_at,
        ))
    return result


@router.get("/", response_model=list[AsignacionConNombres])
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
) -> list[AsignacionConNombres]:
    repo = AsignacionRepository(session, current_user.tenant_id)
    rows = await repo.list_con_nombres(
        rol_id=rol_id,
        materia_id=materia_id,
        vigentes_only=vigentes_only,
    )
    result = []
    for row in rows:
        a = row.asignacion
        result.append(AsignacionConNombres(
            id=a.id,
            tenant_id=a.tenant_id,
            usuario_id=a.usuario_id,
            usuario_nombre=row.usuario_nombre or "",
            usuario_apellidos=row.usuario_apellidos or "",
            rol_id=a.rol_id,
            rol_nombre=row.rol_nombre,
            desde=a.desde,
            hasta=a.hasta,
            materia_id=a.materia_id,
            materia_nombre=row.materia_nombre,
            carrera_id=a.carrera_id,
            cohorte_id=a.cohorte_id,
            comisiones=a.comisiones,
            responsable_id=a.responsable_id,
            estado_vigencia=a.estado_vigencia,
            created_at=a.created_at,
            updated_at=a.updated_at,
        ))
    return result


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
