"""
app/repositories/carrera_repo.py — Repositorio de Carrera (C-06).

Extiende BaseRepository con queries específicos de Carrera:
  - get_by_codigo: busca por código dentro del tenant
  - list_by_estado: lista filtrada por estado de negocio
  - update: aplica un dict de cambios parciales

Invariante: todos los queries filtran por tenant_id y deleted_at IS NULL
(heredado de BaseRepository).
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.carrera import Carrera, CarreraEstado
from app.repositories.base import BaseRepository


class CarreraRepository(BaseRepository[Carrera]):
    """Repositorio tenant-scoped para la entidad Carrera."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Carrera, session, tenant_id)

    async def get_by_codigo(self, codigo: str) -> Carrera | None:
        """Retorna la Carrera con el código dado en este tenant, o None.

        Filtra por tenant_id y deleted_at IS NULL (activas lógicamente).
        No filtra por estado — una carrera inactiva también puede encontrarse
        por código (para detectar duplicados).
        """
        stmt = select(Carrera).where(
            Carrera.tenant_id == self._tenant_id,
            Carrera.codigo == codigo,
            Carrera.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_estado(
        self, estado: CarreraEstado | None = None
    ) -> list[Carrera]:
        """Lista carreras del tenant, opcionalmente filtradas por estado.

        Args:
            estado: Si se provee, filtra solo las carreras con ese estado.
                    Si es None, retorna todas (activas e inactivas lógicamente).

        Returns:
            Lista de Carrera activas lógicamente (deleted_at IS NULL),
            opcionalmente filtradas por estado.
        """
        conditions = [
            Carrera.tenant_id == self._tenant_id,
            Carrera.deleted_at.is_(None),
        ]
        if estado is not None:
            conditions.append(Carrera.estado == estado)
        stmt = select(Carrera).where(*conditions).order_by(Carrera.codigo)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, carrera: Carrera, cambios: dict) -> Carrera:
        """Aplica un dict de cambios parciales a la Carrera y marca como modificada.

        Solo actualiza los campos que están en `cambios` y cuyo valor no sea None.
        Agrega la entidad a la sesión para que SQLAlchemy la detecte como dirty.

        Args:
            carrera: La Carrera a modificar (ya cargada desde la sesión).
            cambios: Diccionario de campo → valor. Los valores None se ignoran.

        Returns:
            La misma Carrera con los cambios aplicados.
        """
        for campo, valor in cambios.items():
            if valor is not None:
                setattr(carrera, campo, valor)
        self._session.add(carrera)
        return carrera
