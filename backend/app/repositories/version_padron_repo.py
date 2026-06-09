"""
app/repositories/version_padron_repo.py — Repository de VersionPadron (C-09).

Tenant-scoped. Gestiona el versionado del padrón:
  - get_activa: versión activa actual para una tripleta
  - desactivar_activa: pone activa=False en la versión activa
  - list_by_tripleta: historial de versiones ordenado por cargado_at DESC
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.version_padron import VersionPadron
from app.repositories.base import BaseRepository


class VersionPadronRepository(BaseRepository[VersionPadron]):
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(VersionPadron, session, tenant_id)

    async def get_activa(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> VersionPadron | None:
        stmt = select(VersionPadron).where(
            VersionPadron.tenant_id == self._tenant_id,
            VersionPadron.materia_id == materia_id,
            VersionPadron.cohorte_id == cohorte_id,
            VersionPadron.activa.is_(True),
            VersionPadron.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def desactivar_activa(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> None:
        stmt = (
            update(VersionPadron)
            .where(
                VersionPadron.tenant_id == self._tenant_id,
                VersionPadron.materia_id == materia_id,
                VersionPadron.cohorte_id == cohorte_id,
                VersionPadron.activa.is_(True),
            )
            .values(activa=False)
        )
        await self._session.execute(stmt)

    async def list_by_tripleta(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> list[VersionPadron]:
        stmt = (
            select(VersionPadron)
            .where(
                VersionPadron.tenant_id == self._tenant_id,
                VersionPadron.materia_id == materia_id,
                VersionPadron.cohorte_id == cohorte_id,
                VersionPadron.deleted_at.is_(None),
            )
            .order_by(VersionPadron.cargado_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def save(self, version: VersionPadron) -> VersionPadron:
        self._session.add(version)
        await self._session.flush()
        return version
