"""
app/repositories/entrada_padron_repo.py — Repository de EntradaPadron (C-09).

Tenant-scoped. Operaciones sobre entradas del padrón:
  - list_by_version: entradas de una versión específica
  - get_by_hash: busca por email_lookup_hash en el tenant (sin filtrar por materia)
  - get_by_hash_for_materia: busca por email_lookup_hash filtrando por materia via version_padron
  - vaciar_tripleta: soft-delete de todas las entradas de (materia, cohorte)
  - save_all: persistir múltiples entradas de una vez
"""
from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entrada_padron import EntradaPadron
from app.models.version_padron import VersionPadron
from app.repositories.base import BaseRepository


class EntradaPadronRepository(BaseRepository[EntradaPadron]):
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(EntradaPadron, session, tenant_id)

    async def list_by_version(self, version_id: uuid.UUID) -> list[EntradaPadron]:
        stmt = select(EntradaPadron).where(
            EntradaPadron.tenant_id == self._tenant_id,
            EntradaPadron.version_id == version_id,
            EntradaPadron.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_hash(self, email_hash: str) -> EntradaPadron | None:
        stmt = select(EntradaPadron).where(
            EntradaPadron.tenant_id == self._tenant_id,
            EntradaPadron.email_lookup_hash == email_hash,
            EntradaPadron.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalars().first()

    async def get_by_hash_for_materia(
        self, email_hash: str, materia_id: uuid.UUID
    ) -> EntradaPadron | None:
        """Busca por email_lookup_hash restringiendo al padrón de la materia indicada.

        Evita que un alumno presente en múltiples materias resuelva al padrón
        incorrecto cuando el tenant reutiliza los mismos emails en distintas materias.
        """
        stmt = (
            select(EntradaPadron)
            .join(VersionPadron, EntradaPadron.version_id == VersionPadron.id)
            .where(
                EntradaPadron.tenant_id == self._tenant_id,
                EntradaPadron.email_lookup_hash == email_hash,
                EntradaPadron.deleted_at.is_(None),
                VersionPadron.materia_id == materia_id,
            )
        )
        result = await self._session.execute(stmt)
        return result.scalars().first()

    async def vaciar_tripleta(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> int:
        from datetime import datetime, timezone

        from sqlalchemy import select as sel

        version_ids_stmt = sel(VersionPadron.id).where(
            VersionPadron.tenant_id == self._tenant_id,
            VersionPadron.materia_id == materia_id,
            VersionPadron.cohorte_id == cohorte_id,
        )
        stmt = (
            update(EntradaPadron)
            .where(
                EntradaPadron.tenant_id == self._tenant_id,
                EntradaPadron.version_id.in_(version_ids_stmt),
                EntradaPadron.deleted_at.is_(None),
            )
            .values(deleted_at=datetime.now(timezone.utc))
        )
        result = await self._session.execute(stmt)
        return result.rowcount

    async def list_all_by_hash_with_version(
        self, email_hash: str
    ) -> list[tuple[EntradaPadron, VersionPadron]]:
        """Retorna pares (EntradaPadron, VersionPadron) para el email_hash dado."""
        stmt = (
            select(EntradaPadron, VersionPadron)
            .join(VersionPadron, EntradaPadron.version_id == VersionPadron.id)
            .where(
                EntradaPadron.tenant_id == self._tenant_id,
                EntradaPadron.email_lookup_hash == email_hash,
                EntradaPadron.deleted_at.is_(None),
                VersionPadron.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        return list(result.all())

    async def save_all(self, entradas: list[EntradaPadron]) -> list[EntradaPadron]:
        self._session.add_all(entradas)
        await self._session.flush()
        return entradas
