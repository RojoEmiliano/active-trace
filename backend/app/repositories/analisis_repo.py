"""
app/repositories/analisis_repo.py — Repository de análisis académico (C-11).

Tenant-scoped. Provee datos crudos para AnalisisService y MonitorService.
El cómputo de lógica de negocio ocurre en los Services — aquí solo queries.

Métodos:
  - get_calificaciones_by_materia_cohorte: todas las Calificacion para una materia+cohorte
  - get_entradas_padron_by_materia_cohorte: EntradaPadron para una materia+cohorte (via VersionPadron)
  - get_umbral_by_asignacion: UmbralMateria de una asignacion_id
  - get_asignaciones_by_usuario: Asignaciones vigentes de un usuario (para monitor de seguimiento)
  - get_calificaciones_by_asignaciones: todas las Calificacion de una lista de asignacion_id
  - get_entradas_padron_by_asignaciones: EntradaPadron para una lista de asignacion_id (via materia+cohorte)
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asignacion import Asignacion
from app.models.calificacion import Calificacion
from app.models.entrada_padron import EntradaPadron
from app.models.umbral_materia import UmbralMateria
from app.models.version_padron import VersionPadron


class AnalisisRepository:
    """Repository de acceso a datos para el módulo de análisis y monitores.

    No hereda de BaseRepository para permitir queries multi-modelo.
    El tenant_id SIEMPRE filtra todas las queries.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------
    # Calificaciones
    # ------------------------------------------------------------------

    async def get_calificaciones_by_materia_cohorte(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> list[Calificacion]:
        """Retorna todas las Calificacion activas para una materia+cohorte en el tenant.

        Filtra por materia_id directamente en Calificacion y por cohorte_id via Asignacion.
        """
        # Obtener asignacion_ids de la materia+cohorte del tenant
        asig_stmt = select(Asignacion.id).where(
            Asignacion.tenant_id == self._tenant_id,
            Asignacion.materia_id == materia_id,
            Asignacion.cohorte_id == cohorte_id,
            Asignacion.deleted_at.is_(None),
        )
        stmt = select(Calificacion).where(
            Calificacion.tenant_id == self._tenant_id,
            Calificacion.materia_id == materia_id,
            Calificacion.asignacion_id.in_(asig_stmt),
            Calificacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_calificaciones_by_materia_cohorte_fecha(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ) -> list[Calificacion]:
        """Calificaciones con filtro opcional de rango de fechas (para F2.9)."""
        asig_stmt = select(Asignacion.id).where(
            Asignacion.tenant_id == self._tenant_id,
            Asignacion.materia_id == materia_id,
            Asignacion.cohorte_id == cohorte_id,
            Asignacion.deleted_at.is_(None),
        )
        stmt = select(Calificacion).where(
            Calificacion.tenant_id == self._tenant_id,
            Calificacion.materia_id == materia_id,
            Calificacion.asignacion_id.in_(asig_stmt),
            Calificacion.deleted_at.is_(None),
        )
        if fecha_desde is not None:
            fecha_desde_dt = datetime(fecha_desde.year, fecha_desde.month, fecha_desde.day)
            stmt = stmt.where(Calificacion.importado_at >= fecha_desde_dt)
        if fecha_hasta is not None:
            from datetime import timezone
            fecha_hasta_dt = datetime(fecha_hasta.year, fecha_hasta.month, fecha_hasta.day, 23, 59, 59)
            stmt = stmt.where(Calificacion.importado_at <= fecha_hasta_dt)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_calificaciones_by_asignacion(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
    ) -> list[Calificacion]:
        """Calificaciones de una asignacion específica en una materia."""
        stmt = select(Calificacion).where(
            Calificacion.tenant_id == self._tenant_id,
            Calificacion.materia_id == materia_id,
            Calificacion.asignacion_id == asignacion_id,
            Calificacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_calificaciones_all_tenant(self) -> list[Calificacion]:
        """Todas las Calificacion activas del tenant (para monitor general)."""
        stmt = select(Calificacion).where(
            Calificacion.tenant_id == self._tenant_id,
            Calificacion.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # EntradaPadron
    # ------------------------------------------------------------------

    async def get_entradas_padron_by_materia_cohorte(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> list[EntradaPadron]:
        """Retorna EntradaPadron activas de la versión más reciente para materia+cohorte."""
        # Buscar VersionPadron para la materia+cohorte del tenant
        version_stmt = select(VersionPadron.id).where(
            VersionPadron.tenant_id == self._tenant_id,
            VersionPadron.materia_id == materia_id,
            VersionPadron.cohorte_id == cohorte_id,
        )
        stmt = select(EntradaPadron).where(
            EntradaPadron.tenant_id == self._tenant_id,
            EntradaPadron.version_id.in_(version_stmt),
            EntradaPadron.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_entradas_padron_all_tenant(self) -> list[EntradaPadron]:
        """Todas las EntradaPadron activas del tenant (para monitor general)."""
        stmt = select(EntradaPadron).where(
            EntradaPadron.tenant_id == self._tenant_id,
            EntradaPadron.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # UmbralMateria
    # ------------------------------------------------------------------

    async def get_umbral_by_asignacion(
        self,
        asignacion_id: uuid.UUID,
    ) -> UmbralMateria | None:
        """Umbral configurado para una asignacion_id."""
        stmt = select(UmbralMateria).where(
            UmbralMateria.tenant_id == self._tenant_id,
            UmbralMateria.asignacion_id == asignacion_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Asignaciones (para monitores)
    # ------------------------------------------------------------------

    async def get_asignaciones_vigentes_by_usuario(
        self,
        usuario_id: uuid.UUID,
    ) -> list[Asignacion]:
        """Asignaciones vigentes de un usuario en el tenant."""
        hoy = date.today()
        stmt = select(Asignacion).where(
            Asignacion.tenant_id == self._tenant_id,
            Asignacion.usuario_id == usuario_id,
            Asignacion.deleted_at.is_(None),
            Asignacion.desde <= hoy,
            (Asignacion.hasta.is_(None) | (Asignacion.hasta >= hoy)),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
