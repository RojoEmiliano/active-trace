"""
app/repositories/salario_base_repo.py — Repository para SalarioBase (C-18).

Expone CRUD tenant-scoped + get_vigente(rol, periodo) para el cálculo de liquidaciones.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.liquidacion import SalarioBase
from app.repositories.base import BaseRepository


def _first_day(periodo: str) -> date:
    """Convierte 'AAAA-MM' al primer día del mes."""
    year, month = int(periodo[:4]), int(periodo[5:7])
    return date(year, month, 1)


class SalarioBaseRepository(BaseRepository[SalarioBase]):
    """Repository tenant-scoped para la grilla de salarios base."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(SalarioBase, session, tenant_id)

    async def create(self, data_dict: dict) -> SalarioBase:
        obj = SalarioBase(**data_dict)
        await self.add(obj)
        await self._session.flush()
        return obj

    async def update(self, obj_id: uuid.UUID, data_dict: dict) -> SalarioBase | None:
        obj = await self.get_by_id(obj_id)
        if obj is None:
            return None
        for key, value in data_dict.items():
            setattr(obj, key, value)
        self._session.add(obj)
        await self._session.flush()
        return obj

    async def get_vigente(self, rol: str, periodo: str) -> SalarioBase | None:
        """Devuelve el SalarioBase activo para un rol en el período dado.

        Un registro es vigente para el período si:
          - deleted_at IS NULL
          - desde <= primer día del mes
          - hasta IS NULL OR hasta >= primer día del mes
        """
        ref = _first_day(periodo)
        stmt = (
            select(SalarioBase)
            .where(
                and_(
                    SalarioBase.tenant_id == self._tenant_id,
                    SalarioBase.deleted_at.is_(None),
                    SalarioBase.rol == rol,
                    SalarioBase.desde <= ref,
                    or_(
                        SalarioBase.hasta.is_(None),
                        SalarioBase.hasta >= ref,
                    ),
                )
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
