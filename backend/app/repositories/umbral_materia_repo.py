"""
app/repositories/umbral_materia_repo.py — Repository de UmbralMateria (C-10).

Tenant-scoped. Operaciones:
  - get_by_asignacion: umbral configurado para una asignacion_id
  - save: persist un nuevo UmbralMateria (flush, no commit)
  - update_fields: actualiza campos de un umbral existente
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.umbral_materia import UmbralMateria
from app.repositories.base import BaseRepository


class UmbralMateriaRepository(BaseRepository[UmbralMateria]):
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(UmbralMateria, session, tenant_id)

    async def get_by_asignacion(self, asignacion_id: uuid.UUID) -> UmbralMateria | None:
        stmt = select(UmbralMateria).where(
            UmbralMateria.tenant_id == self._tenant_id,
            UmbralMateria.asignacion_id == asignacion_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def save(self, umbral: UmbralMateria) -> UmbralMateria:
        self._session.add(umbral)
        await self._session.flush()
        return umbral

    async def update_fields(
        self,
        umbral: UmbralMateria,
        umbral_pct: int | None,
        valores_aprobatorios: list[str] | None,
    ) -> UmbralMateria:
        if umbral_pct is not None:
            umbral.umbral_pct = umbral_pct
        if valores_aprobatorios is not None:
            umbral.valores_aprobatorios = valores_aprobatorios
        await self._session.flush()
        return umbral
