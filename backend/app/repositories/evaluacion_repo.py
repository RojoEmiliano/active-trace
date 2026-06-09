"""
app/repositories/evaluacion_repo.py — Repository de Evaluacion (C-14).

Tenant-scoped. Extiende BaseRepository con:
  - get_for_update(id): SELECT FOR UPDATE para operación atómica de reserva (D2).
  - get_metricas(tenant_id): contadores agregados del módulo (convocatorias, alumnos, reservas, notas).
"""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evaluacion import (
    Evaluacion,
    EvaluacionAlumno,
    ReservaEvaluacion,
    ReservaEstado,
    ResultadoEvaluacion,
)
from app.repositories.base import BaseRepository


class EvaluacionRepository(BaseRepository[Evaluacion]):
    """Repository tenant-scoped para Evaluacion (convocatoria de coloquio).

    Hereda CRUD básico de BaseRepository.
    Agrega métodos específicos del dominio de coloquios.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Evaluacion, session, tenant_id)

    async def get_for_update(self, evaluacion_id: uuid.UUID) -> Evaluacion | None:
        """Obtiene una Evaluacion con SELECT FOR UPDATE para lock pesimista.

        Decisión D2: usado en el flujo de reserva para garantizar atomicidad
        del control de cupos. El lock dura mientras la transacción esté abierta.

        Returns:
            Evaluacion con row lock si existe y pertenece al tenant, None si no.
        """
        stmt = (
            select(Evaluacion)
            .where(
                Evaluacion.id == evaluacion_id,
                Evaluacion.tenant_id == self._tenant_id,
                Evaluacion.deleted_at.is_(None),
            )
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_metricas(self) -> dict:
        """Retorna contadores agregados del módulo de coloquios para el tenant.

        Calcula en una sola pasada:
          - convocatorias_activas: evaluaciones activas del tenant
          - total_alumnos_convocados: sum de alumnos habilitados en todas las convocatorias activas
          - reservas_activas: reservas en estado Activa del tenant
          - notas_registradas: resultados registrados del tenant

        Returns:
            dict con keys: convocatorias_activas, total_alumnos_convocados,
                           reservas_activas, notas_registradas
        """
        # Convocatorias activas
        stmt_conv = select(func.count(Evaluacion.id)).where(
            Evaluacion.tenant_id == self._tenant_id,
            Evaluacion.deleted_at.is_(None),
        )
        convocatorias_activas = (await self._session.execute(stmt_conv)).scalar_one() or 0

        # Alumnos convocados (en convocatorias activas del tenant)
        stmt_alumnos = (
            select(func.count(EvaluacionAlumno.id))
            .join(Evaluacion, EvaluacionAlumno.evaluacion_id == Evaluacion.id)
            .where(
                Evaluacion.tenant_id == self._tenant_id,
                Evaluacion.deleted_at.is_(None),
            )
        )
        total_alumnos_convocados = (await self._session.execute(stmt_alumnos)).scalar_one() or 0

        # Reservas activas del tenant
        stmt_reservas = select(func.count(ReservaEvaluacion.id)).where(
            ReservaEvaluacion.tenant_id == self._tenant_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        )
        reservas_activas = (await self._session.execute(stmt_reservas)).scalar_one() or 0

        # Notas registradas del tenant
        stmt_notas = select(func.count(ResultadoEvaluacion.id)).where(
            ResultadoEvaluacion.tenant_id == self._tenant_id,
            ResultadoEvaluacion.deleted_at.is_(None),
        )
        notas_registradas = (await self._session.execute(stmt_notas)).scalar_one() or 0

        return {
            "convocatorias_activas": convocatorias_activas,
            "total_alumnos_convocados": total_alumnos_convocados,
            "reservas_activas": reservas_activas,
            "notas_registradas": notas_registradas,
        }

    async def count_reservas_activas(self, evaluacion_id: uuid.UUID) -> int:
        """Cuenta reservas activas para una convocatoria (para cálculo de cupos libres)."""
        stmt = select(func.count(ReservaEvaluacion.id)).where(
            ReservaEvaluacion.evaluacion_id == evaluacion_id,
            ReservaEvaluacion.estado == ReservaEstado.activa,
            ReservaEvaluacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() or 0
