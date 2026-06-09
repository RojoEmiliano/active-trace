"""
app/repositories/reserva_repo.py — Repository de ReservaEvaluacion (C-14).

Métodos específicos del dominio de reservas:
  - get_activa_por_alumno_evaluacion: detección de duplicado antes de reservar
  - count_activas: conteo de cupos consumidos para una convocatoria
  - get_agenda: listado de reservas activas con datos del alumno para coordinadores
  - get_por_alumno: reservas activas de un alumno (mis-reservas)
"""
from __future__ import annotations

import uuid

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evaluacion import ReservaEvaluacion, ReservaEstado
from app.models.usuario import Usuario
from app.repositories.base import BaseRepository


class ReservaRepository(BaseRepository[ReservaEvaluacion]):
    """Repository tenant-scoped para ReservaEvaluacion."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(ReservaEvaluacion, session, tenant_id)

    async def get_activa_por_alumno_evaluacion(
        self,
        alumno_id: uuid.UUID,
        evaluacion_id: uuid.UUID,
    ) -> ReservaEvaluacion | None:
        """Busca una reserva Activa del alumno en la convocatoria dada.

        Usado para verificar duplicados antes de crear una nueva reserva.
        """
        stmt = select(ReservaEvaluacion).where(
            ReservaEvaluacion.tenant_id == self._tenant_id,
            ReservaEvaluacion.alumno_id == alumno_id,
            ReservaEvaluacion.evaluacion_id == evaluacion_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_activas(self, evaluacion_id: uuid.UUID) -> int:
        """Cuenta reservas Activas para una convocatoria (cupos consumidos)."""
        stmt = select(func.count(ReservaEvaluacion.id)).where(
            ReservaEvaluacion.evaluacion_id == evaluacion_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() or 0

    async def get_agenda(
        self,
        evaluacion_id: uuid.UUID | None = None,
    ) -> list[ReservaEvaluacion]:
        """Listado de reservas activas del tenant, opcionalmente filtrado por convocatoria.

        Para coordinadores/admins. Incluye las reservas en estado Activa.
        """
        stmt = select(ReservaEvaluacion).where(
            ReservaEvaluacion.tenant_id == self._tenant_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        )
        if evaluacion_id is not None:
            stmt = stmt.where(ReservaEvaluacion.evaluacion_id == evaluacion_id)
        stmt = stmt.order_by(ReservaEvaluacion.fecha_hora)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_por_alumno(self, alumno_id: uuid.UUID) -> list[ReservaEvaluacion]:
        """Reservas activas de un alumno en el tenant (mis-reservas)."""
        stmt = select(ReservaEvaluacion).where(
            ReservaEvaluacion.tenant_id == self._tenant_id,
            ReservaEvaluacion.alumno_id == alumno_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        ).order_by(ReservaEvaluacion.fecha_hora)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_activas_por_evaluacion(self, evaluacion_id: uuid.UUID) -> list[ReservaEvaluacion]:
        """Todas las reservas activas de una convocatoria (para cancelación masiva al cerrar)."""
        stmt = select(ReservaEvaluacion).where(
            ReservaEvaluacion.evaluacion_id == evaluacion_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
