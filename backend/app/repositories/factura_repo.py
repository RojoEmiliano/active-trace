"""
app/repositories/factura_repo.py — Repository para Factura (C-18).

Expone CRUD tenant-scoped con filtros por usuario_id, estado, periodo.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import NamedTuple

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.factura import Factura, FacturaEstado
from app.repositories.base import BaseRepository


class FacturaConNombresRow(NamedTuple):
    factura: Factura
    usuario_nombre: str | None
    usuario_apellidos: str | None


class FacturaRepository(BaseRepository[Factura]):
    """Repository tenant-scoped para Factura."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Factura, session, tenant_id)

    async def create(self, data_dict: dict) -> Factura:
        obj = Factura(**data_dict)
        await self.add(obj)
        await self._session.flush()
        return obj

    async def update(self, obj_id: uuid.UUID, data_dict: dict) -> Factura | None:
        obj = await self.get_by_id(obj_id)
        if obj is None:
            return None
        for key, value in data_dict.items():
            setattr(obj, key, value)
        self._session.add(obj)
        await self._session.flush()
        await self._session.refresh(obj)
        return obj

    async def list_filtrado(
        self,
        usuario_id: uuid.UUID | None = None,
        estado: FacturaEstado | None = None,
        periodo: str | None = None,
    ) -> list[Factura]:
        """Lista facturas activas con filtros opcionales."""
        conditions = [
            Factura.tenant_id == self._tenant_id,
            Factura.deleted_at.is_(None),
        ]
        if usuario_id is not None:
            conditions.append(Factura.usuario_id == usuario_id)
        if estado is not None:
            conditions.append(Factura.estado == estado)
        if periodo is not None:
            conditions.append(Factura.periodo == periodo)
        stmt = select(Factura).where(and_(*conditions))
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_filtrado_con_nombres(
        self,
        usuario_id: uuid.UUID | None = None,
        estado: FacturaEstado | None = None,
        periodo: str | None = None,
    ) -> list[FacturaConNombresRow]:
        """Lista facturas con nombre y apellidos del docente vía JOIN."""
        from app.models.usuario import Usuario

        conditions = [
            Factura.tenant_id == self._tenant_id,
            Factura.deleted_at.is_(None),
        ]
        if usuario_id is not None:
            conditions.append(Factura.usuario_id == usuario_id)
        if estado is not None:
            conditions.append(Factura.estado == estado)
        if periodo is not None:
            conditions.append(Factura.periodo == periodo)

        stmt = (
            select(
                Factura,
                Usuario.nombre.label("u_nombre"),
                Usuario.apellidos.label("u_apellidos"),
            )
            .join(Usuario, Factura.usuario_id == Usuario.id)
            .where(and_(*conditions))
        )
        result = await self._session.execute(stmt)
        return [
            FacturaConNombresRow(row[0], row[1], row[2])
            for row in result.all()
        ]

    async def get_activa_usuario_periodo(
        self,
        usuario_id: uuid.UUID,
        periodo: str,
    ) -> Factura | None:
        """Devuelve la factura activa del usuario para el período (si existe).

        Usado para validar unicidad (usuario_id, periodo) antes de crear.
        """
        stmt = (
            select(Factura)
            .where(
                and_(
                    Factura.tenant_id == self._tenant_id,
                    Factura.deleted_at.is_(None),
                    Factura.usuario_id == usuario_id,
                    Factura.periodo == periodo,
                )
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def marcar_abonada(self, factura_id: uuid.UUID) -> Factura | None:
        """Transiciona la factura a estado 'abonada' y registra abonada_at."""
        obj = await self.get_by_id(factura_id)
        if obj is None:
            return None
        obj.estado = FacturaEstado.abonada
        obj.abonada_at = datetime.now(timezone.utc)
        self._session.add(obj)
        await self._session.flush()
        await self._session.refresh(obj)
        return obj
