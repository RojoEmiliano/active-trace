"""
app/repositories/comunicacion_repo.py — Repository de comunicaciones (C-12).

Tenant-scoped excepto los métodos del worker (que operan globalmente para poder
procesar mensajes de cualquier tenant sin conocer el tenant_id de antemano).

Métodos tenant-scoped:
  - create_lote           — crea N Comunicacion con el mismo lote_id
  - get_pendientes_por_lote — obtiene mensajes Pendiente de un lote
  - get_by_id             — obtiene un mensaje por ID
  - update_estado         — persiste cambio de estado
  - list_by_filtros       — panel de seguimiento con filtros

Métodos del worker (sin scope de tenant):
  - get_enviando_activos      — SELECT FOR UPDATE SKIP LOCKED
  - get_enviando_bloqueados   — mensajes Enviando > cutoff para recovery
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comunicacion import Comunicacion, ComunicacionEstado
from app.schemas.comunicacion import PanelFiltrosSchema


class ComunicacionRepository:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID | None = None) -> None:
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    async def create_lote(
        self,
        tenant_id: uuid.UUID,
        enviado_por_id: uuid.UUID,
        materia_id: uuid.UUID,
        lote_id: uuid.UUID,
        mensajes: list[dict],
    ) -> list[Comunicacion]:
        """Crea N Comunicacion con el mismo lote_id.

        mensajes: lista de dicts con keys 'destinatario', 'asunto', 'cuerpo'.
        """
        creadas: list[Comunicacion] = []
        for m in mensajes:
            c = Comunicacion(
                tenant_id=tenant_id,
                enviado_por_id=enviado_por_id,
                materia_id=materia_id,
                lote_id=lote_id,
                destinatario=m["destinatario"],
                asunto=m["asunto"],
                cuerpo=m["cuerpo"],
                estado=ComunicacionEstado.pendiente,
                intentos=0,
            )
            self._session.add(c)
            creadas.append(c)
        await self._session.flush()
        return creadas

    async def update_estado(
        self,
        comunicacion: Comunicacion,
        nuevo_estado: ComunicacionEstado,
        enviado_at: datetime | None = None,
    ) -> None:
        comunicacion.estado = nuevo_estado
        if enviado_at is not None:
            comunicacion.enviado_at = enviado_at
        self._session.add(comunicacion)
        await self._session.flush()

    async def increment_intentos(self, comunicacion: Comunicacion) -> None:
        comunicacion.intentos += 1
        self._session.add(comunicacion)
        await self._session.flush()

    # ------------------------------------------------------------------
    # Lectura tenant-scoped
    # ------------------------------------------------------------------

    async def get_by_id(self, comunicacion_id: uuid.UUID) -> Comunicacion | None:
        stmt = select(Comunicacion).where(
            Comunicacion.tenant_id == self._tenant_id,
            Comunicacion.id == comunicacion_id,
            Comunicacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_pendientes_por_lote(self, lote_id: uuid.UUID) -> list[Comunicacion]:
        stmt = select(Comunicacion).where(
            Comunicacion.tenant_id == self._tenant_id,
            Comunicacion.lote_id == lote_id,
            Comunicacion.estado == ComunicacionEstado.pendiente,
            Comunicacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_filtros(self, filtros: PanelFiltrosSchema) -> list[Comunicacion]:
        stmt = select(Comunicacion).where(
            Comunicacion.tenant_id == self._tenant_id,
            Comunicacion.deleted_at.is_(None),
        )
        if filtros.estado is not None:
            stmt = stmt.where(Comunicacion.estado == filtros.estado)
        if filtros.lote_id is not None:
            stmt = stmt.where(Comunicacion.lote_id == filtros.lote_id)
        if filtros.materia_id is not None:
            stmt = stmt.where(Comunicacion.materia_id == filtros.materia_id)
        if filtros.desde is not None:
            stmt = stmt.where(Comunicacion.created_at >= filtros.desde)
        if filtros.hasta is not None:
            stmt = stmt.where(Comunicacion.created_at <= filtros.hasta)
        stmt = stmt.order_by(Comunicacion.created_at.desc())
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Worker — sin scope de tenant (opera globalmente)
    # ------------------------------------------------------------------

    async def get_enviando_activos(self, limit: int = 50) -> list[Comunicacion]:
        """SELECT FOR UPDATE SKIP LOCKED — seguro para worker concurrente."""
        from sqlalchemy import text

        stmt = (
            select(Comunicacion)
            .where(
                Comunicacion.estado == ComunicacionEstado.enviando,
                Comunicacion.deleted_at.is_(None),
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_enviando_bloqueados(self, cutoff: datetime) -> list[Comunicacion]:
        """Mensajes en Enviando con updated_at < cutoff (worker caído)."""
        stmt = select(Comunicacion).where(
            Comunicacion.estado == ComunicacionEstado.enviando,
            Comunicacion.updated_at < cutoff,
            Comunicacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
