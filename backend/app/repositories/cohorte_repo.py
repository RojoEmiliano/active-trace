"""
app/repositories/cohorte_repo.py — Repositorio de Cohorte (C-06).

Extiende BaseRepository con queries específicos de Cohorte:
  - get_by_nombre_en_carrera: unicidad (carrera_id, nombre) dentro del tenant
  - list_by_filtro: lista con filtros por carrera y/o estado
  - update: aplica un dict de cambios parciales

Invariante: todos los queries filtran por tenant_id y deleted_at IS NULL.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cohorte import Cohorte, CohorteEstado
from app.repositories.base import BaseRepository


class CohorteRepository(BaseRepository[Cohorte]):
    """Repositorio tenant-scoped para la entidad Cohorte."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Cohorte, session, tenant_id)

    async def get_by_nombre_en_carrera(
        self, carrera_id: uuid.UUID, nombre: str
    ) -> Cohorte | None:
        """Retorna la Cohorte con (carrera_id, nombre) en este tenant, o None.

        Verifica la unicidad del trío (tenant_id, carrera_id, nombre) antes
        de una inserción para dar mensajes de error informativos (HTTP 409).

        Args:
            carrera_id: UUID de la carrera.
            nombre: Nombre de la cohorte a buscar.

        Returns:
            La Cohorte encontrada, o None si no existe.
        """
        stmt = select(Cohorte).where(
            Cohorte.tenant_id == self._tenant_id,
            Cohorte.carrera_id == carrera_id,
            Cohorte.nombre == nombre,
            Cohorte.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_filtro(
        self,
        carrera_id: uuid.UUID | None = None,
        estado: CohorteEstado | None = None,
    ) -> list[Cohorte]:
        """Lista cohortes del tenant con filtros opcionales.

        Args:
            carrera_id: Si se provee, filtra solo las cohortes de esa carrera.
            estado: Si se provee, filtra solo las cohortes con ese estado.

        Returns:
            Lista de Cohorte activas lógicamente, con los filtros aplicados.
        """
        conditions = [
            Cohorte.tenant_id == self._tenant_id,
            Cohorte.deleted_at.is_(None),
        ]
        if carrera_id is not None:
            conditions.append(Cohorte.carrera_id == carrera_id)
        if estado is not None:
            conditions.append(Cohorte.estado == estado)
        stmt = select(Cohorte).where(*conditions).order_by(Cohorte.nombre)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, cohorte: Cohorte, cambios: dict) -> Cohorte:
        """Aplica un dict de cambios parciales a la Cohorte.

        Solo actualiza los campos que están en `cambios` y cuyo valor no sea None.
        Nota: vig_hasta puede actualizarse a None (vigencia abierta); para eso
        el caller debe pasar un valor centinela o el service debe manejarlo.
        En esta implementación se ignoran valores None salvo que el campo sea
        explícitamente permitido para None (vig_hasta).

        Args:
            cohorte: La Cohorte a modificar.
            cambios: Diccionario de campo → valor.

        Returns:
            La misma Cohorte con los cambios aplicados.
        """
        # Campos que pueden ser None explícitamente
        nullable_fields = {"vig_hasta"}

        for campo, valor in cambios.items():
            if valor is not None or campo in nullable_fields:
                setattr(cohorte, campo, valor)
        self._session.add(cohorte)
        return cohorte
