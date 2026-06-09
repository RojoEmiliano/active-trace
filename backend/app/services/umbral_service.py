"""
app/services/umbral_service.py — Gestión del umbral de aprobación por asignación (C-10).

Operaciones:
  - get_or_default: retorna el UmbralMateria o un objeto en memoria con defaults
  - crear: persiste un nuevo UmbralMateria
  - actualizar: actualiza campos de un UmbralMateria existente
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.umbral_materia import UmbralMateria, _DEFAULT_VALORES_APROBATORIOS
from app.repositories.umbral_materia_repo import UmbralMateriaRepository

_DEFAULT_UMBRAL_PCT = 60


class UmbralService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = UmbralMateriaRepository(session, tenant_id)

    async def get_or_default(self, asignacion_id: uuid.UUID) -> UmbralMateria:
        """Retorna el umbral configurado o un objeto en memoria con defaults."""
        existing = await self._repo.get_by_asignacion(asignacion_id)
        if existing:
            return existing
        # Objeto en memoria — NO se persiste; id=None lo marca como tal
        obj = UmbralMateria(
            tenant_id=self._tenant_id,
            asignacion_id=asignacion_id,
            materia_id=uuid.UUID(int=0),  # placeholder — not persisted
            umbral_pct=_DEFAULT_UMBRAL_PCT,
            valores_aprobatorios=list(_DEFAULT_VALORES_APROBATORIOS),
        )
        obj.id = None  # UUIDPrimaryKeyMixin auto-genera en __init__; anulamos para indicar no persistido
        return obj

    async def crear(
        self,
        asignacion_id: uuid.UUID,
        materia_id: uuid.UUID,
        umbral_pct: int,
        valores_aprobatorios: list[str],
    ) -> UmbralMateria:
        existing = await self._repo.get_by_asignacion(asignacion_id)
        if existing:
            raise HTTPException(
                status_code=409,
                detail="Ya existe un umbral para esta asignación. Use PUT para actualizar.",
            )
        umbral = UmbralMateria(
            tenant_id=self._tenant_id,
            asignacion_id=asignacion_id,
            materia_id=materia_id,
            umbral_pct=umbral_pct,
            valores_aprobatorios=valores_aprobatorios,
        )
        return await self._repo.save(umbral)

    async def actualizar(
        self,
        umbral_id: uuid.UUID,
        umbral_pct: int | None,
        valores_aprobatorios: list[str] | None,
    ) -> UmbralMateria:
        from sqlalchemy import select
        from app.models.umbral_materia import UmbralMateria as UM
        stmt = select(UM).where(UM.id == umbral_id, UM.tenant_id == self._tenant_id)
        result = await self._session.execute(stmt)
        umbral = result.scalar_one_or_none()
        if umbral is None:
            raise HTTPException(status_code=404, detail="Umbral no encontrado")
        return await self._repo.update_fields(umbral, umbral_pct, valores_aprobatorios)
