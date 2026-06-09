"""
app/repositories/resultado_repo.py — Repository de ResultadoEvaluacion (C-14).

Métodos específicos:
  - get_por_evaluacion: listado de resultados de una convocatoria
  - get_por_alumno_evaluacion: resultado de un alumno en una convocatoria (unicidad)
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evaluacion import ResultadoEvaluacion
from app.repositories.base import BaseRepository


class ResultadoRepository(BaseRepository[ResultadoEvaluacion]):
    """Repository tenant-scoped para ResultadoEvaluacion."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(ResultadoEvaluacion, session, tenant_id)

    async def get_por_evaluacion(self, evaluacion_id: uuid.UUID) -> list[ResultadoEvaluacion]:
        """Listado de resultados de una convocatoria, ordenados por alumno_id."""
        stmt = select(ResultadoEvaluacion).where(
            ResultadoEvaluacion.tenant_id == self._tenant_id,
            ResultadoEvaluacion.evaluacion_id == evaluacion_id,
            ResultadoEvaluacion.deleted_at.is_(None),
        ).order_by(ResultadoEvaluacion.created_at)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_por_alumno_evaluacion(
        self,
        alumno_id: uuid.UUID,
        evaluacion_id: uuid.UUID,
    ) -> ResultadoEvaluacion | None:
        """Resultado de un alumno en una convocatoria (para verificar duplicados)."""
        stmt = select(ResultadoEvaluacion).where(
            ResultadoEvaluacion.tenant_id == self._tenant_id,
            ResultadoEvaluacion.alumno_id == alumno_id,
            ResultadoEvaluacion.evaluacion_id == evaluacion_id,
            ResultadoEvaluacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
