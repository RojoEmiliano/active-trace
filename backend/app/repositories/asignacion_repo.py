"""
app/repositories/asignacion_repo.py — Repositorio de Asignacion (C-07).

Queries tenant-scoped. Filtros de vigencia temporal aplicados en list_vigentes.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asignacion import Asignacion
from app.repositories.base import BaseRepository


class AsignacionRepository(BaseRepository[Asignacion]):
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Asignacion, session, tenant_id)

    async def list_vigentes(
        self,
        usuario_id: uuid.UUID | None = None,
    ) -> list[Asignacion]:
        """Retorna asignaciones vigentes (desde <= hoy AND (hasta IS NULL OR hasta >= hoy))."""
        hoy = date.today()
        stmt = (
            select(Asignacion)
            .where(
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.deleted_at.is_(None),
                Asignacion.desde <= hoy,
                (Asignacion.hasta.is_(None) | (Asignacion.hasta >= hoy)),
            )
        )
        if usuario_id is not None:
            stmt = stmt.where(Asignacion.usuario_id == usuario_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_usuario(self, usuario_id: uuid.UUID) -> list[Asignacion]:
        """Retorna todas las asignaciones (vigentes y vencidas) de un usuario."""
        stmt = (
            select(Asignacion)
            .where(
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.usuario_id == usuario_id,
                Asignacion.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_filtro(
        self,
        rol_id: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
        vigentes_only: bool = False,
    ) -> list[Asignacion]:
        """Retorna asignaciones con filtros opcionales."""
        hoy = date.today()
        stmt = select(Asignacion).where(
            Asignacion.tenant_id == self._tenant_id,
            Asignacion.deleted_at.is_(None),
        )
        if rol_id is not None:
            stmt = stmt.where(Asignacion.rol_id == rol_id)
        if materia_id is not None:
            stmt = stmt.where(Asignacion.materia_id == materia_id)
        if carrera_id is not None:
            stmt = stmt.where(Asignacion.carrera_id == carrera_id)
        if cohorte_id is not None:
            stmt = stmt.where(Asignacion.cohorte_id == cohorte_id)
        if vigentes_only:
            stmt = stmt.where(
                Asignacion.desde <= hoy,
                (Asignacion.hasta.is_(None) | (Asignacion.hasta >= hoy)),
            )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_usuario_ids(self, usuario_ids: list[uuid.UUID]) -> list[Asignacion]:
        """Retorna asignaciones de los usuarios indicados (lookup de existencia)."""
        if not usuario_ids:
            return []
        stmt = select(Asignacion).where(
            Asignacion.tenant_id == self._tenant_id,
            Asignacion.usuario_id.in_(usuario_ids),
            Asignacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, asignacion: Asignacion, cambios: dict) -> Asignacion:
        for field, value in cambios.items():
            setattr(asignacion, field, value)
        self._session.add(asignacion)
        return asignacion
