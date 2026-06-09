"""
app/api/v1/routers/coloquios/resultados.py — Endpoints de resultados de coloquio (C-14).

Todos los endpoints requieren permiso `coloquios:gestionar` (COORDINADOR, ADMIN).

Endpoints:
  POST   /convocatorias/{id}/resultados   → registrar resultado (201)
  GET    /convocatorias/{id}/resultados   → consultar resultados (200)
  PATCH  /resultados/{resultado_id}       → modificar nota final (200)
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.coloquio import ResultadoCreate, ResultadoOut, ResultadoUpdate
from app.services.coloquio_service import ColoquioService

router = APIRouter()


@router.post(
    "/convocatorias/{evaluacion_id}/resultados",
    response_model=ResultadoOut,
    status_code=status.HTTP_201_CREATED,
)
async def registrar_resultado(
    evaluacion_id: uuid.UUID,
    body: ResultadoCreate,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ResultadoOut:
    """Registra la nota final de un alumno en una convocatoria.

    Verifica unicidad (un resultado por par evaluacion-alumno).
    """
    service = ColoquioService(session, current_user.tenant_id)
    result = await service.registrar_resultado(
        evaluacion_id=evaluacion_id,
        alumno_id=body.alumno_id,
        nota_final=body.nota_final,
        actor_id=current_user.id,
    )
    await session.commit()
    return result


@router.get(
    "/convocatorias/{evaluacion_id}/resultados",
    response_model=list[ResultadoOut],
)
async def listar_resultados(
    evaluacion_id: uuid.UUID,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ResultadoOut]:
    """Lista resultados de una convocatoria con datos del alumno."""
    service = ColoquioService(session, current_user.tenant_id)
    return await service.listar_resultados(evaluacion_id=evaluacion_id)


@router.patch("/resultados/{resultado_id}", response_model=ResultadoOut)
async def modificar_resultado(
    resultado_id: uuid.UUID,
    body: ResultadoUpdate,
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ResultadoOut:
    """Modifica la nota_final de un resultado existente.

    Genera auditoría COLOQUIO_RESULTADO_MODIFICAR con nota anterior y nueva.
    """
    service = ColoquioService(session, current_user.tenant_id)
    result = await service.modificar_resultado(
        resultado_id=resultado_id,
        nota_final=body.nota_final,
        actor_id=current_user.id,
    )
    await session.commit()
    return result
