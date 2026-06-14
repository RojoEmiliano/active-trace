"""
app/repositories/guardia_repo.py — Repository de guardias (C-13).

Task 4.2:
  - create_guardia
  - get_guardias
  - get_guardias_export

Todos los métodos filtran por tenant_id y deleted_at IS NULL.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.guardia import Guardia


class GuardiaRepository:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def create_guardia(self, guardia: Guardia) -> Guardia:
        """Persiste una Guardia con el tenant_id del contexto."""
        guardia.tenant_id = self._tenant_id
        self._session.add(guardia)
        await self._session.flush()
        return guardia

    async def get_guardias(
        self,
        *,
        asignacion_id: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
        creada_desde: datetime | None = None,
        creada_hasta: datetime | None = None,
    ) -> list[Guardia]:
        """Lista guardias del tenant con filtros opcionales.

        Para el TUTOR, se pasa su asignacion_id como filtro obligatorio.
        Para COORDINADOR/ADMIN, asignacion_id es opcional.
        """
        stmt = (
            select(Guardia)
            .where(
                Guardia.tenant_id == self._tenant_id,
                Guardia.deleted_at.is_(None),
            )
            .order_by(Guardia.fecha_hora.desc())
        )
        if asignacion_id is not None:
            stmt = stmt.where(Guardia.asignacion_id == asignacion_id)
        if materia_id is not None:
            stmt = stmt.where(Guardia.materia_id == materia_id)
        if carrera_id is not None:
            stmt = stmt.where(Guardia.carrera_id == carrera_id)
        if cohorte_id is not None:
            stmt = stmt.where(Guardia.cohorte_id == cohorte_id)
        if creada_desde is not None:
            stmt = stmt.where(Guardia.created_at >= creada_desde)
        if creada_hasta is not None:
            stmt = stmt.where(Guardia.created_at <= creada_hasta)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_guardias_export(
        self,
        *,
        asignacion_id: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
        creada_desde: datetime | None = None,
        creada_hasta: datetime | None = None,
    ) -> list[Guardia]:
        """Misma consulta que get_guardias pero semánticamente para exportación."""
        return await self.get_guardias(
            asignacion_id=asignacion_id,
            materia_id=materia_id,
            carrera_id=carrera_id,
            cohorte_id=cohorte_id,
            creada_desde=creada_desde,
            creada_hasta=creada_hasta,
        )
