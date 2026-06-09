"""
app/api/v1/routers/coloquios/reservas.py — Endpoints de reservas de turno (C-14).

Endpoints para ALUMNO (requieren `coloquios:reservar`):
  POST   /convocatorias/{id}/reservas  → reservar turno (201)
  DELETE /reservas/{reserva_id}        → cancelar reserva propia (204)
  GET    /mis-reservas                 → ver reservas propias (200)

Endpoints para COORDINADOR/ADMIN (requieren `coloquios:gestionar`):
  GET    /reservas                     → agenda completa del tenant (200)

Regla de seguridad: el `alumno_id` en la reserva se toma SIEMPRE de la sesión JWT.
Nunca del body de la petición.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.coloquio import ReservaCreate, ReservaOut
from app.services.coloquio_service import ColoquioService

router = APIRouter()


@router.post(
    "/convocatorias/{evaluacion_id}/reservas",
    response_model=ReservaOut,
    status_code=status.HTTP_201_CREATED,
)
async def reservar_turno(
    evaluacion_id: uuid.UUID,
    body: ReservaCreate,
    _: None = Depends(require_permission("coloquios:reservar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ReservaOut:
    """Reserva un turno en una convocatoria de coloquio.

    El `alumno_id` se toma exclusivamente de la sesión JWT — nunca del body.
    Verifica: habilitación del alumno, cupos disponibles, no-duplicado.
    """
    service = ColoquioService(session, current_user.tenant_id)
    result = await service.reservar_turno(
        evaluacion_id=evaluacion_id,
        alumno_id=current_user.id,
        fecha_hora=body.fecha_hora,
        actor_id=current_user.id,
    )
    await session.commit()
    return result


@router.delete(
    "/reservas/{reserva_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def cancelar_reserva(
    reserva_id: uuid.UUID,
    _: None = Depends(require_permission("coloquios:reservar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Cancela la reserva propia del alumno (estado → Cancelada)."""
    service = ColoquioService(session, current_user.tenant_id)
    await service.cancelar_reserva(
        reserva_id=reserva_id,
        alumno_id=current_user.id,
    )
    await session.commit()


@router.get("/mis-reservas", response_model=list[ReservaOut])
async def mis_reservas(
    _: None = Depends(require_permission("coloquios:reservar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ReservaOut]:
    """Lista las reservas activas del alumno autenticado."""
    from app.repositories.reserva_repo import ReservaRepository

    repo = ReservaRepository(session, current_user.tenant_id)
    reservas = await repo.get_por_alumno(current_user.id)
    return [ReservaOut.model_validate(r) for r in reservas]


@router.get("/reservas", response_model=list[ReservaOut])
async def agenda_reservas(
    evaluacion_id: uuid.UUID | None = Query(default=None),
    _: None = Depends(require_permission("coloquios:gestionar")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ReservaOut]:
    """Agenda de reservas activas del tenant para COORDINADOR/ADMIN.

    Filtrable por `evaluacion_id` (opcional).
    """
    from app.repositories.reserva_repo import ReservaRepository

    repo = ReservaRepository(session, current_user.tenant_id)
    reservas = await repo.get_agenda(evaluacion_id=evaluacion_id)
    return [ReservaOut.model_validate(r) for r in reservas]
