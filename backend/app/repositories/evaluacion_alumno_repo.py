"""
app/repositories/evaluacion_alumno_repo.py — Repository de EvaluacionAlumno (C-14).

Gestiona la tabla asociativa de alumnos habilitados por convocatoria.

Métodos:
  - importar(evaluacion_id, alumno_ids, tenant_id): upsert masivo (INSERT OR IGNORE)
  - alumno_habilitado(evaluacion_id, alumno_id): verificación de habilitación
  - count_convocados(evaluacion_id): total de alumnos habilitados
"""
from __future__ import annotations

import uuid

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evaluacion import EvaluacionAlumno


class EvaluacionAlumnoRepository:
    """Repository para la tabla asociativa EvaluacionAlumno.

    No hereda BaseRepository porque EvaluacionAlumno no tiene SoftDeleteMixin
    y la operación principal es un upsert masivo.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def importar(
        self,
        evaluacion_id: uuid.UUID,
        alumno_ids: list[uuid.UUID],
        tenant_id: uuid.UUID,
    ) -> int:
        """Upsert masivo de alumnos habilitados.

        Para cada alumno_id: si el par (evaluacion_id, alumno_id) ya existe,
        no duplica. Retorna la cantidad total de alumnos vinculados tras el upsert
        (no el delta, sino el total actual).

        Implementado con INSERT + on_conflict_do_nothing a nivel de aplicación
        (verificación previa) para compatibilidad con async SQLAlchemy.
        """
        nuevos = 0
        for alumno_id in alumno_ids:
            # Verificar si ya existe antes de insertar
            exists = await self.alumno_habilitado(evaluacion_id, alumno_id)
            if not exists:
                ea = EvaluacionAlumno(
                    evaluacion_id=evaluacion_id,
                    alumno_id=alumno_id,
                    tenant_id=tenant_id,
                )
                self._session.add(ea)
                nuevos += 1
        if nuevos > 0:
            await self._session.flush()

        return await self.count_convocados(evaluacion_id)

    async def alumno_habilitado(
        self,
        evaluacion_id: uuid.UUID,
        alumno_id: uuid.UUID,
    ) -> bool:
        """Verifica si un alumno está habilitado para una convocatoria."""
        stmt = select(EvaluacionAlumno).where(
            EvaluacionAlumno.evaluacion_id == evaluacion_id,
            EvaluacionAlumno.alumno_id == alumno_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def count_convocados(self, evaluacion_id: uuid.UUID) -> int:
        """Total de alumnos habilitados para una convocatoria."""
        stmt = select(func.count(EvaluacionAlumno.id)).where(
            EvaluacionAlumno.evaluacion_id == evaluacion_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() or 0

    async def list_evaluacion_ids_por_alumno(
        self,
        alumno_id: uuid.UUID,
    ) -> set[uuid.UUID]:
        """Retorna el conjunto de evaluacion_id para los que el alumno está habilitado."""
        stmt = select(EvaluacionAlumno.evaluacion_id).where(
            EvaluacionAlumno.alumno_id == alumno_id,
        )
        result = await self._session.execute(stmt)
        return {row[0] for row in result.fetchall()}
