"""
app/repositories/liquidacion_repo.py — Repository para Liquidacion (C-18).

Expone CRUD tenant-scoped + queries de dominio:
  - get_by_periodo(cohorte_id, periodo) — lista liquidaciones del período
  - get_cerrada(cohorte_id, periodo) — verifica si existe alguna cerrada
  - cerrar_todas(cohorte_id, periodo) — transiciona estado abierta→cerrada
  - get_historial(cohorte_id) — períodos únicos con estado consolidado
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import NamedTuple

from sqlalchemy import and_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.liquidacion import Liquidacion, LiquidacionEstado
from app.repositories.base import BaseRepository


class LiquidacionConNombresRow(NamedTuple):
    liquidacion: Liquidacion
    usuario_nombre: str | None
    usuario_apellidos: str | None


class LiquidacionRepository(BaseRepository[Liquidacion]):
    """Repository tenant-scoped para Liquidacion."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Liquidacion, session, tenant_id)

    async def create(self, data_dict: dict) -> Liquidacion:
        obj = Liquidacion(**data_dict)
        await self.add(obj)
        await self._session.flush()
        return obj

    async def update(self, obj_id: uuid.UUID, data_dict: dict) -> Liquidacion | None:
        obj = await self.get_by_id(obj_id)
        if obj is None:
            return None
        for key, value in data_dict.items():
            setattr(obj, key, value)
        self._session.add(obj)
        await self._session.flush()
        return obj

    async def get_by_periodo(
        self,
        cohorte_id: uuid.UUID,
        periodo: str,
    ) -> list[Liquidacion]:
        """Devuelve todas las liquidaciones activas de un período/cohorte."""
        stmt = (
            select(Liquidacion)
            .where(
                and_(
                    Liquidacion.tenant_id == self._tenant_id,
                    Liquidacion.deleted_at.is_(None),
                    Liquidacion.cohorte_id == cohorte_id,
                    Liquidacion.periodo == periodo,
                )
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_periodo_con_nombres(
        self,
        cohorte_id: uuid.UUID,
        periodo: str,
    ) -> list[LiquidacionConNombresRow]:
        """Lista liquidaciones del período con nombre y apellidos del docente vía JOIN."""
        from app.models.usuario import Usuario

        stmt = (
            select(
                Liquidacion,
                Usuario.nombre.label("u_nombre"),
                Usuario.apellidos.label("u_apellidos"),
            )
            .join(Usuario, Liquidacion.usuario_id == Usuario.id)
            .where(
                and_(
                    Liquidacion.tenant_id == self._tenant_id,
                    Liquidacion.deleted_at.is_(None),
                    Liquidacion.cohorte_id == cohorte_id,
                    Liquidacion.periodo == periodo,
                )
            )
        )
        result = await self._session.execute(stmt)
        return [
            LiquidacionConNombresRow(row[0], row[1], row[2])
            for row in result.all()
        ]

    async def get_by_usuario_periodo(
        self,
        usuario_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        periodo: str,
    ) -> Liquidacion | None:
        """Devuelve la liquidación de un docente específico en un período."""
        stmt = (
            select(Liquidacion)
            .where(
                and_(
                    Liquidacion.tenant_id == self._tenant_id,
                    Liquidacion.deleted_at.is_(None),
                    Liquidacion.usuario_id == usuario_id,
                    Liquidacion.cohorte_id == cohorte_id,
                    Liquidacion.periodo == periodo,
                )
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def hay_cerradas(self, cohorte_id: uuid.UUID, periodo: str) -> bool:
        """Devuelve True si existe al menos una liquidación cerrada en el período."""
        rows = await self.get_by_periodo(cohorte_id, periodo)
        return any(r.estado == LiquidacionEstado.cerrada for r in rows)

    async def cerrar_todas(self, cohorte_id: uuid.UUID, periodo: str) -> int:
        """Transiciona todas las liquidaciones abiertas del período a 'cerrada'.

        Devuelve el número de registros actualizados.
        """
        stmt = (
            update(Liquidacion)
            .where(
                and_(
                    Liquidacion.tenant_id == self._tenant_id,
                    Liquidacion.deleted_at.is_(None),
                    Liquidacion.cohorte_id == cohorte_id,
                    Liquidacion.periodo == periodo,
                    Liquidacion.estado == LiquidacionEstado.abierta,
                )
            )
            .values(
                estado=LiquidacionEstado.cerrada,
                updated_at=datetime.now(timezone.utc),
            )
        )
        result = await self._session.execute(stmt)
        return result.rowcount  # type: ignore[return-value]
