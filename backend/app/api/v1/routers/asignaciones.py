"""
app/api/v1/routers/asignaciones.py — Endpoints CRUD de Asignacion (C-07).

Endpoints:
  POST   /api/v1/asignaciones/     → crear asignación (201)
  GET    /api/v1/asignaciones/     → listar asignaciones (200)
  GET    /api/v1/asignaciones/{id} → obtener asignación (200)
  PATCH  /api/v1/asignaciones/{id} → actualizar parcial (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_any_permission, require_permission
from app.models.usuario import Usuario
from app.schemas.asignacion import AsignacionConNombres, AsignacionCreate, AsignacionRead, AsignacionUpdate
from app.services.asignacion_service import AsignacionService

router = APIRouter(prefix="/api/v1/asignaciones", tags=["asignaciones"])


@router.get("/me", response_model=list[AsignacionRead], status_code=status.HTTP_200_OK)
async def mis_asignaciones(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionRead]:
    """Retorna las asignaciones vigentes del usuario autenticado."""
    from app.repositories.asignacion_repo import AsignacionRepository
    repo = AsignacionRepository(session, current_user.tenant_id)
    asignaciones = await repo.list_vigentes(usuario_id=current_user.id)
    return [AsignacionRead.model_validate(a) for a in asignaciones]


@router.post("/", response_model=AsignacionRead, status_code=status.HTTP_201_CREATED)
async def crear_asignacion(
    body: AsignacionCreate,
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AsignacionRead:
    service = AsignacionService(session, current_user.tenant_id)
    asignacion = await service.crear(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(asignacion)
    return AsignacionRead.model_validate(asignacion)


@router.get("/", response_model=list[AsignacionConNombres], status_code=status.HTTP_200_OK)
async def listar_asignaciones(
    rol_id: uuid.UUID | None = Query(default=None),
    materia_id: uuid.UUID | None = Query(default=None),
    carrera_id: uuid.UUID | None = Query(default=None),
    vigentes_only: bool = Query(default=False),
    _: None = Depends(require_any_permission("equipos:asignar", "estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AsignacionConNombres]:
    service = AsignacionService(session, current_user.tenant_id)
    return await service.listar_con_nombres(
        rol_id=rol_id, materia_id=materia_id, carrera_id=carrera_id, vigentes_only=vigentes_only
    )


@router.get("/{asignacion_id}", response_model=AsignacionRead, status_code=status.HTTP_200_OK)
async def obtener_asignacion(
    asignacion_id: uuid.UUID,
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AsignacionRead:
    service = AsignacionService(session, current_user.tenant_id)
    asignacion = await service.obtener(asignacion_id)
    return AsignacionRead.model_validate(asignacion)


@router.patch("/{asignacion_id}", response_model=AsignacionRead, status_code=status.HTTP_200_OK)
async def actualizar_asignacion(
    asignacion_id: uuid.UUID,
    body: AsignacionUpdate,
    _: None = Depends(require_permission("equipos:asignar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AsignacionRead:
    service = AsignacionService(session, current_user.tenant_id)
    asignacion = await service.actualizar(asignacion_id, body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(asignacion)
    return AsignacionRead.model_validate(asignacion)
