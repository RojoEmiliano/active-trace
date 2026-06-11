"""
app/repositories/salario_plus_repo.py — Repository para SalarioPlus (C-18).

Expone CRUD tenant-scoped + get_vigentes_por_periodo(periodo) para el cálculo.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.liquidacion import SalarioPlus
from app.repositories.base import BaseRepository


def _first_day(periodo: str) -> date:
    """Convierte 'AAAA-MM' al primer día del mes."""
    year, month = int(periodo[:4]), int(periodo[5:7])
    return date(year, month, 1)


class SalarioPlusRepository(BaseRepository[SalarioPlus]):
    """Repository tenant-scoped para la grilla de plus."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(SalarioPlus, session, tenant_id)

    async def create(self, data_dict: dict) -> SalarioPlus:
        obj = SalarioPlus(**data_dict)
        await self.add(obj)
        await self._session.flush()
        return obj

    async def update(self, obj_id: uuid.UUID, data_dict: dict) -> SalarioPlus | None:
        obj = await self.get_by_id(obj_id)
        if obj is None:
            return None
        for key, value in data_dict.items():
            setattr(obj, key, value)
        self._session.add(obj)
        await self._session.flush()
        return obj

    async def get_vigentes_por_periodo(self, periodo: str) -> list[SalarioPlus]:
        """Devuelve todos los SalarioPlus activos para el período dado.

        Un registro es vigente si:
          - deleted_at IS NULL
          - desde <= primer día del mes
          - hasta IS NULL OR hasta >= primer día del mes
        """
        ref = _first_day(periodo)
        stmt = (
            select(SalarioPlus)
            .where(
                and_(
                    SalarioPlus.tenant_id == self._tenant_id,
                    SalarioPlus.deleted_at.is_(None),
                    SalarioPlus.desde <= ref,
                    or_(
                        SalarioPlus.hasta.is_(None),
                        SalarioPlus.hasta >= ref,
                    ),
                )
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
