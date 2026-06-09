"""
app/api/v1/routers/programas.py — Endpoints de ProgramaMateria (C-17).

Endpoints:
  POST   /api/v1/programas          → crear/reemplazar programa (201)
  GET    /api/v1/programas          → consultar programa activo por filtros (200)
  DELETE /api/v1/programas/{id}     → soft delete (204)

Todos los endpoints de escritura requieren permiso 'estructura:gestionar'.
El router no contiene lógica de negocio — orquesta ProgramaMateriaService.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.programas import ProgramaMateriaCreate, ProgramaMateriaResponse
from app.services.programa_materia_service import ProgramaMateriaService

router = APIRouter(prefix="/api/v1/programas", tags=["programas"])


@router.post(
    "",
    response_model=ProgramaMateriaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear o reemplazar programa de materia",
)
async def crear_programa(
    body: ProgramaMateriaCreate,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ProgramaMateriaResponse:
    """Crear o reemplazar el programa oficial de una materia.

    Si ya existe un programa activo para la misma combinación
    (tenant, materia, carrera, cohorte), lo elimina lógicamente y crea uno nuevo
    (upsert lógico — D2).

    Requiere permiso 'estructura:gestionar' (COORDINADOR / ADMIN).
    Retorna 404 si materia, carrera o cohorte no existen en el tenant.
    """
    service = ProgramaMateriaService(session, current_user.tenant_id)
    programa = await service.crear(body, actor_id=current_user.id)
    await session.commit()
    await session.refresh(programa)
    return ProgramaMateriaResponse.model_validate(programa)


@router.get(
    "",
    response_model=ProgramaMateriaResponse,
    status_code=status.HTTP_200_OK,
    summary="Consultar programa activo de una materia",
)
async def obtener_programa(
    materia_id: uuid.UUID = Query(..., description="UUID de la Materia"),
    carrera_id: uuid.UUID = Query(..., description="UUID de la Carrera"),
    cohorte_id: uuid.UUID = Query(..., description="UUID de la Cohorte"),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ProgramaMateriaResponse:
    """Obtener el programa activo para una combinación materia × carrera × cohorte.

    Retorna 404 si no existe programa activo para la combinación.
    Solo retorna programas del tenant del usuario autenticado.
    """
    service = ProgramaMateriaService(session, current_user.tenant_id)
    programa = await service.obtener_activo(materia_id, carrera_id, cohorte_id)
    return ProgramaMateriaResponse.model_validate(programa)


@router.delete(
    "/{programa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar programa de materia (soft delete)",
)
async def eliminar_programa(
    programa_id: uuid.UUID,
    _: None = Depends(require_permission("estructura:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Eliminar lógicamente un programa de materia.

    Requiere permiso 'estructura:gestionar'.
    Retorna 404 si el programa no existe o ya fue eliminado.
    """
    service = ProgramaMateriaService(session, current_user.tenant_id)
    await service.eliminar(programa_id)
    await session.commit()
