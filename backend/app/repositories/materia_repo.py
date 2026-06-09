"""
app/repositories/materia_repo.py — Repositorio de Materia (C-06).

Extiende BaseRepository con queries específicos de Materia:
  - get_by_codigo: busca por código dentro del tenant
  - list_by_estado: lista filtrada por estado de negocio
  - update: aplica un dict de cambios parciales

Invariante: todos los queries filtran por tenant_id y deleted_at IS NULL.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.materia import Materia, MateriaEstado
from app.repositories.base import BaseRepository


class MateriaRepository(BaseRepository[Materia]):
    """Repositorio tenant-scoped para la entidad Materia."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Materia, session, tenant_id)

    async def get_by_codigo(self, codigo: str) -> Materia | None:
        """Retorna la Materia con el código dado en este tenant, o None.

        Filtra por tenant_id y deleted_at IS NULL.
        No filtra por estado — una materia inactiva también puede encontrarse
        por código (para detectar duplicados).

        Args:
            codigo: Código de la materia a buscar.

        Returns:
            La Materia encontrada, o None si no existe.
        """
        stmt = select(Materia).where(
            Materia.tenant_id == self._tenant_id,
            Materia.codigo == codigo,
            Materia.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_estado(
        self, estado: MateriaEstado | None = None
    ) -> list[Materia]:
        """Lista materias del tenant, opcionalmente filtradas por estado.

        Args:
            estado: Si se provee, filtra solo las materias con ese estado.
                    Si es None, retorna todas (activas e inactivas lógicamente).

        Returns:
            Lista de Materia activas lógicamente (deleted_at IS NULL).
        """
        conditions = [
            Materia.tenant_id == self._tenant_id,
            Materia.deleted_at.is_(None),
        ]
        if estado is not None:
            conditions.append(Materia.estado == estado)
        stmt = select(Materia).where(*conditions).order_by(Materia.codigo)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, materia: Materia, cambios: dict) -> Materia:
        """Aplica un dict de cambios parciales a la Materia.

        Solo actualiza los campos que están en `cambios` y cuyo valor no sea None.

        Args:
            materia: La Materia a modificar.
            cambios: Diccionario de campo → valor. Los valores None se ignoran.

        Returns:
            La misma Materia con los cambios aplicados.
        """
        for campo, valor in cambios.items():
            if valor is not None:
                setattr(materia, campo, valor)
        self._session.add(materia)
        return materia
