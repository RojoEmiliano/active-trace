"""
app/api/v1/routers/fechas_academicas.py — Endpoints de FechaAcademica (C-17).

IMPORTANTE: el endpoint /fragmento-lms DEBE registrarse ANTES de /{fecha_id}
para evitar que FastAPI interprete "fragmento-lms" como un UUID.

Endpoints:
  POST   /api/v1/fechas-academicas                  → crear fecha (201)
  GET    /api/v1/fechas-academicas                  → listar con filtros (200)
  GET    /api/v1/fechas-academicas/fragmento-lms    → generar fragmento markdown (200)
  PATCH  /api/v1/fechas-academicas/{id}             → editar fecha (200)
  DELETE /api/v1/fechas-academicas/{id}             → soft delete (204)

Endpoints de escritura requieren permiso 'estructura:gestionar'.
El router no contiene lógica de negocio — orquesta FechaAcademicaService.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.fecha_academica import TipoFechaAcademica
from app.models.usuario import Usuario
from app.schemas.fechas_academicas import (
    FechaAcademicaCreate,
    FechaAcademicaResponse,
    FechaAcademicaUpdate,
    FragmentoLmsResponse,
)
from app.services.fecha_academica_service import FechaAcademicaService

router = APIRouter(prefix="/api/v1/fechas-academicas", tags=["fechas-academicas"])


@router.post(
    "",
    response_model=FechaAcademicaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear fecha académica",
)
async def crear_fecha(
    body: FechaAcademicaCreate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> FechaAcademicaResponse:
    """Registrar una nueva fecha evaluativa en el calendario académico.

    Requiere permiso 'estructura:gestionar'.
    Retorna 409 si ya existe una fecha activa con la misma combinación
    (tenant, materia, cohorte, tipo, numero).
    """
    service = FechaAcademicaService(session, current_user.tenant_id)
    fecha = await service.crear(body)
    await session.commit()
    await session.refresh(fecha)
    return FechaAcademicaResponse.model_validate(fecha)


@router.get(
    "",
    response_model=list[FechaAcademicaResponse],
    status_code=status.HTTP_200_OK,
    summary="Listar fechas académicas",
)
async def listar_fechas(
    materia_id: uuid.UUID | None = Query(default=None, description="Filtrar por Materia"),
    cohorte_id: uuid.UUID | None = Query(default=None, description="Filtrar por Cohorte"),
    tipo: TipoFechaAcademica | None = Query(
        default=None,
        description="Filtrar por tipo: Parcial, TP, Coloquio, Recuperatorio",
    ),
    periodo: str | None = Query(
        default=None,
        description="Filtrar por período informativo (ej: '2026-1')",
    ),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[FechaAcademicaResponse]:
    """Listar fechas académicas activas del tenant con filtros opcionales.

    Retorna lista ordenada por fecha ascendente.
    Retorna lista vacía si no hay resultados para los filtros dados.
    """
    service = FechaAcademicaService(session, current_user.tenant_id)
    fechas = await service.listar(
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        tipo=tipo,
        periodo=periodo,
    )
    return [FechaAcademicaResponse.model_validate(f) for f in fechas]


# IMPORTANTE: /fragmento-lms ANTES de /{fecha_id} para evitar conflicto de rutas
@router.get(
    "/fragmento-lms",
    response_model=FragmentoLmsResponse,
    status_code=status.HTTP_200_OK,
    summary="Generar fragmento markdown para publicar en LMS",
)
async def fragmento_lms(
    materia_id: uuid.UUID = Query(..., description="UUID de la Materia"),
    cohorte_id: uuid.UUID = Query(..., description="UUID de la Cohorte"),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> FragmentoLmsResponse:
    """Generar fragmento de texto markdown con las fechas evaluativas para el LMS.

    El texto generado está listo para copiar al aula virtual (mismo patrón F6.4
    de encuentros). No llama a Moodle WS — es solo lectura.

    Retorna fragmento vacío si no hay fechas activas para la combinación.
    """
    service = FechaAcademicaService(session, current_user.tenant_id)
    fragmento = await service.generar_fragmento_lms(materia_id, cohorte_id)
    return FragmentoLmsResponse(fragmento=fragmento)


@router.patch(
    "/{fecha_id}",
    response_model=FechaAcademicaResponse,
    status_code=status.HTTP_200_OK,
    summary="Editar fecha académica",
)
async def actualizar_fecha(
    fecha_id: uuid.UUID,
    body: FechaAcademicaUpdate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> FechaAcademicaResponse:
    """Actualizar parcialmente una fecha académica (PATCH semántico).

    Solo se actualizan los campos provistos.
    Requiere permiso 'estructura:gestionar'.
    Retorna 404 si la fecha no existe o ya fue eliminada.
    """
    service = FechaAcademicaService(session, current_user.tenant_id)
    fecha = await service.actualizar(fecha_id, body)
    await session.commit()
    await session.refresh(fecha)
    return FechaAcademicaResponse.model_validate(fecha)


@router.delete(
    "/{fecha_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar fecha académica (soft delete)",
)
async def eliminar_fecha(
    fecha_id: uuid.UUID,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Eliminar lógicamente una fecha académica.

    Requiere permiso 'estructura:gestionar'.
    Retorna 404 si la fecha no existe o ya fue eliminada.
    """
    service = FechaAcademicaService(session, current_user.tenant_id)
    await service.eliminar(fecha_id)
    await session.commit()
