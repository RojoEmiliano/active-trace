"""
app/repositories/calificacion_repo.py — Repository de Calificacion (C-10).

Tenant-scoped. Operaciones:
  - list_by_materia_asignacion: calificaciones de una asignación en una materia
  - list_by_entrada_padron: calificaciones de un alumno específico
  - save_all: bulk insert de calificaciones (flush, no commit)
  - vaciar_asignacion: soft-delete de todas las calificaciones de una asignación
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calificacion import Calificacion
from app.repositories.base import BaseRepository


class CalificacionRepository(BaseRepository[Calificacion]):
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Calificacion, session, tenant_id)

    async def list_by_materia_asignacion(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
    ) -> list[Calificacion]:
        stmt = (
            select(Calificacion)
            .where(
                Calificacion.tenant_id == self._tenant_id,
                Calificacion.materia_id == materia_id,
                Calificacion.asignacion_id == asignacion_id,
                Calificacion.deleted_at.is_(None),
            )
            .order_by(Calificacion.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_entrada_padron(
        self,
        entrada_padron_id: uuid.UUID,
    ) -> list[Calificacion]:
        stmt = (
            select(Calificacion)
            .where(
                Calificacion.tenant_id == self._tenant_id,
                Calificacion.entrada_padron_id == entrada_padron_id,
                Calificacion.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def save_all(self, calificaciones: list[Calificacion]) -> list[Calificacion]:
        for cal in calificaciones:
            self._session.add(cal)
        await self._session.flush()
        return calificaciones

    async def vaciar_asignacion(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
    ) -> int:
        stmt = (
            update(Calificacion)
            .where(
                Calificacion.tenant_id == self._tenant_id,
                Calificacion.materia_id == materia_id,
                Calificacion.asignacion_id == asignacion_id,
                Calificacion.deleted_at.is_(None),
            )
            .values(deleted_at=datetime.now(timezone.utc))
            .returning(Calificacion.id)
        )
        result = await self._session.execute(stmt)
        return len(result.fetchall())
