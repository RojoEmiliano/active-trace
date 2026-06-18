"""
app/api/v1/routers/coloquios/convocatorias.py — Endpoints de gestión de convocatorias (C-14).

Todos los endpoints requieren permiso `coloquios:gestionar` (COORDINADOR, ADMIN).

Endpoints:
  POST   /convocatorias                    → crear convocatoria (201)
  GET    /convocatorias                    → listar con métricas (200)
  PATCH  /convocatorias/{id}               → editar convocatoria (200)
  DELETE /convocatorias/{id}               → cerrar convocatoria (204)
  POST   /convocatorias/{id}/alumnos       → importar alumnos habilitados (200)
  GET    /metricas                         → panel de métricas globales (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_any_permission, require_permission
from app.models.usuario import Usuario
from app.schemas.coloquio import (
    AlumnosImportPayload,
    AlumnosImportResult,
    ConvocatoriaCreate,
    ConvocatoriaOut,
    ConvocatoriaUpdate,
    MetricasColoquiosOut,
)
from app.services.coloquio_service import ColoquioService

router = APIRouter()


@router.post(
    "/convocatorias",
    response_model=ConvocatoriaOut,
    status_code=status.HTTP_201_CREATED,
)
async def crear_convocatoria(
    body: ConvocatoriaCreate,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ConvocatoriaOut:
    """Crea una nueva convocatoria de evaluación oral.

    Requiere permiso `coloquios:gestionar` (COORDINADOR, ADMIN).
    El `tenant_id` se toma exclusivamente de la sesión JWT.
    """
    service = ColoquioService(session, current_user.tenant_id)
    result = await service.crear_convocatoria(data=body, actor_id=current_user.id)
    await session.commit()
    return result


@router.get("/convocatorias", response_model=list[ConvocatoriaOut])
async def listar_convocatorias(
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ConvocatoriaOut]:
    """Lista todas las convocatorias activas del tenant. Solo para coordinadores."""
    service = ColoquioService(session, current_user.tenant_id)
    return await service.listar_convocatorias()


@router.get("/convocatorias/mis-convocatorias", response_model=list[ConvocatoriaOut])
async def listar_mis_convocatorias(
    _: None = Depends(require_permission("coloquios:reservar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ConvocatoriaOut]:
    """Lista las convocatorias para las que el alumno autenticado está habilitado."""
    service = ColoquioService(session, current_user.tenant_id)
    return await service.listar_mis_convocatorias(alumno_id=current_user.id)


@router.patch("/convocatorias/{evaluacion_id}", response_model=ConvocatoriaOut)
async def actualizar_convocatoria(
    evaluacion_id: uuid.UUID,
    body: ConvocatoriaUpdate,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ConvocatoriaOut:
    """Edita una convocatoria existente (instancia, dias_disponibles, cupos_por_dia)."""
    service = ColoquioService(session, current_user.tenant_id)
    result = await service.actualizar_convocatoria(evaluacion_id=evaluacion_id, data=body)
    await session.commit()
    return result


@router.delete(
    "/convocatorias/{evaluacion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def cerrar_convocatoria(
    evaluacion_id: uuid.UUID,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Cierra una convocatoria (soft delete) y cancela todas sus reservas activas."""
    service = ColoquioService(session, current_user.tenant_id)
    await service.cerrar_convocatoria(evaluacion_id=evaluacion_id, actor_id=current_user.id)
    await session.commit()


@router.post("/convocatorias/{evaluacion_id}/alumnos", response_model=AlumnosImportResult)
async def importar_alumnos(
    evaluacion_id: uuid.UUID,
    body: AlumnosImportPayload,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AlumnosImportResult:
    """Importa (upsert) alumnos habilitados para una convocatoria."""
    service = ColoquioService(session, current_user.tenant_id)
    result = await service.importar_alumnos(
        evaluacion_id=evaluacion_id,
        alumno_ids=body.alumno_ids,
        actor_id=current_user.id,
    )
    await session.commit()
    return result


@router.get("/metricas", response_model=MetricasColoquiosOut)
async def get_metricas(
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MetricasColoquiosOut:
    """Panel de métricas globales del módulo de coloquios para el tenant."""
    service = ColoquioService(session, current_user.tenant_id)
    return await service.get_metricas()
