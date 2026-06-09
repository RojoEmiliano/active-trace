"""
app/repositories/permiso_repo.py — Repositorio del catálogo global de permisos (C-04).

Sin scope de tenant: los permisos son globales al sistema.
Solo lectura desde el dominio — el catálogo se administra via migración/seed.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.permiso import Permiso


class PermisoRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_all(self) -> list[Permiso]:
        result = await self._session.execute(select(Permiso).order_by(Permiso.nombre))
        return list(result.scalars().all())

    async def get_by_id(self, permiso_id: uuid.UUID) -> Permiso | None:
        result = await self._session.execute(
            select(Permiso).where(Permiso.id == permiso_id)
        )
        return result.scalar_one_or_none()

    async def get_by_nombre(self, nombre: str) -> Permiso | None:
        result = await self._session.execute(
            select(Permiso).where(Permiso.nombre == nombre)
        )
        return result.scalar_one_or_none()
