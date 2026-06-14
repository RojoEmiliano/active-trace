"""
app/repositories/encuentro_repo.py — Repository de encuentros (C-13).

Task 4.1:
  - create_slot
  - create_instancias_bulk
  - get_slots_by_asignacion
  - get_instancias_by_slot
  - get_instancia_by_id
  - update_instancia
  - get_all_instancias_admin

Todos los métodos filtran por tenant_id y deleted_at IS NULL.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.encuentros import EstadoInstancia, InstanciaEncuentro, SlotEncuentro


class EncuentroRepository:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------
    # SlotEncuentro
    # ------------------------------------------------------------------

    async def create_slot(self, slot: SlotEncuentro) -> SlotEncuentro:
        """Persiste un SlotEncuentro con el tenant_id del contexto."""
        slot.tenant_id = self._tenant_id
        self._session.add(slot)
        await self._session.flush()
        return slot

    async def get_slots_by_asignacion(
        self, asignacion_id: uuid.UUID
    ) -> list[SlotEncuentro]:
        """Retorna todos los slots activos de una asignación en el tenant."""
        stmt = (
            select(SlotEncuentro)
            .where(
                SlotEncuentro.tenant_id == self._tenant_id,
                SlotEncuentro.asignacion_id == asignacion_id,
                SlotEncuentro.deleted_at.is_(None),
            )
            .order_by(SlotEncuentro.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_slot_by_id(self, slot_id: uuid.UUID) -> SlotEncuentro | None:
        """Retorna un slot por ID, con scope de tenant."""
        stmt = select(SlotEncuentro).where(
            SlotEncuentro.id == slot_id,
            SlotEncuentro.tenant_id == self._tenant_id,
            SlotEncuentro.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # InstanciaEncuentro
    # ------------------------------------------------------------------

    async def create_instancias_bulk(
        self, instancias: list[InstanciaEncuentro]
    ) -> list[InstanciaEncuentro]:
        """Persiste una lista de instancias en bulk con el tenant_id del contexto."""
        for inst in instancias:
            inst.tenant_id = self._tenant_id
            self._session.add(inst)
        await self._session.flush()
        return instancias

    async def get_instancias_by_slot(
        self, slot_id: uuid.UUID
    ) -> list[InstanciaEncuentro]:
        """Retorna todas las instancias activas de un slot, ordenadas por fecha."""
        stmt = (
            select(InstanciaEncuentro)
            .where(
                InstanciaEncuentro.tenant_id == self._tenant_id,
                InstanciaEncuentro.slot_id == slot_id,
                InstanciaEncuentro.deleted_at.is_(None),
            )
            .order_by(InstanciaEncuentro.fecha_hora.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_instancia_by_id(
        self, instancia_id: uuid.UUID
    ) -> InstanciaEncuentro | None:
        """Retorna una instancia por ID con scope de tenant."""
        stmt = select(InstanciaEncuentro).where(
            InstanciaEncuentro.id == instancia_id,
            InstanciaEncuentro.tenant_id == self._tenant_id,
            InstanciaEncuentro.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_instancia(
        self,
        instancia: InstanciaEncuentro,
        *,
        estado: EstadoInstancia | None = None,
        meet_url: str | None = None,
        video_url: str | None = None,
        comentario: str | None = None,
    ) -> InstanciaEncuentro:
        """Actualiza campos editables de una instancia (partial update)."""
        if estado is not None:
            instancia.estado = estado
        if meet_url is not None:
            instancia.meet_url = meet_url
        if video_url is not None:
            instancia.video_url = video_url
        if comentario is not None:
            instancia.comentario = comentario
        self._session.add(instancia)
        await self._session.flush()
        return instancia

    async def get_all_instancias_admin(
        self,
        *,
        materia_id: uuid.UUID | None = None,
        estado: EstadoInstancia | None = None,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        asignacion_id: uuid.UUID | None = None,
    ) -> list[InstanciaEncuentro]:
        """Vista admin: todas las instancias del tenant con filtros opcionales.

        Hace un JOIN con slot_encuentro para poder filtrar por asignacion_id.
        El filtro de materia_id requiere join adicional con asignaciones.
        """
        from app.models.asignacion import Asignacion

        stmt = (
            select(InstanciaEncuentro)
            .join(SlotEncuentro, InstanciaEncuentro.slot_id == SlotEncuentro.id)
            .where(
                InstanciaEncuentro.tenant_id == self._tenant_id,
                InstanciaEncuentro.deleted_at.is_(None),
                SlotEncuentro.deleted_at.is_(None),
            )
            .order_by(InstanciaEncuentro.fecha_hora.asc())
        )
        if estado is not None:
            stmt = stmt.where(InstanciaEncuentro.estado == estado)
        if fecha_desde is not None:
            stmt = stmt.where(InstanciaEncuentro.fecha_hora >= fecha_desde)
        if fecha_hasta is not None:
            stmt = stmt.where(InstanciaEncuentro.fecha_hora <= fecha_hasta)
        if asignacion_id is not None:
            stmt = stmt.where(SlotEncuentro.asignacion_id == asignacion_id)
        if materia_id is not None:
            stmt = stmt.join(
                Asignacion, SlotEncuentro.asignacion_id == Asignacion.id
            ).where(
                Asignacion.materia_id == materia_id,
                Asignacion.deleted_at.is_(None),
            )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
