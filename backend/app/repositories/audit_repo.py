"""
app/repositories/audit_repo.py — Append-only repository for AuditLog (C-05 + C-19).

Design (D-01 from design.md C-05):
  - Only `create` is exposed for writes — no update, delete, soft_delete.
  - AuditRepository is NOT tenant-scoped in constructor: audit is cross-tenant
    by design (the platform writes audit entries across tenants). The tenant_id
    is passed explicitly to `create` as a required argument.
  - No BaseRepository inheritance (BaseRepository is tenant-scoped and includes
    soft_delete — neither applies to AuditLog).

C-19 extensions (read-only, D-01/D-02/D-03/D-04 from design.md C-19):
  - list_log: paginación offset/limit con filtros, máx 500 registros
  - metrics_acciones_por_dia: GROUP BY DATE(fecha_hora) en SQL puro
  - metrics_comunicaciones_por_docente: filtra COMUNICACION_* GROUP BY actor_id, accion
  - metrics_interacciones_por_docente_materia: GROUP BY actor_id, materia_id, accion
  - latest_actions: últimas N acciones ordenadas por fecha_hora DESC

Immutability (two-level, D-01 C-05):
  App level: no update/delete methods exist on this class.
  DB level: PostgreSQL triggers tg_audit_log_no_update / tg_audit_log_no_delete
            raise EXCEPTION 'audit_log is immutable' on any UPDATE or DELETE.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import false, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


class AuditRepository:
    """Append-only repository for AuditLog.

    Only exposes `create`. No update, no delete, no soft_delete.
    The tenant_id is passed as an argument to `create` (not in constructor)
    because the audit log records cross-tenant activity at the platform level.

    Args:
        session: The async database session for this request.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        actor_id: uuid.UUID,
        tenant_id: uuid.UUID,
        accion: str,
        *,
        detalle: dict | None = None,
        filas_afectadas: int = 0,
        materia_id: uuid.UUID | None = None,
        impersonado_id: uuid.UUID | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        """Create and persist a new AuditLog entry.

        Adds the entry to the session without committing. The caller controls
        the transaction — `create` only does session.add() + flush().

        Args:
            actor_id: UUID of the real authenticated user (never the impersonated user).
            tenant_id: UUID of the tenant context for this action.
            accion: Standardized action code (e.g. "IMPERSONACION_INICIAR").
            detalle: Optional structured context as a dict (stored as JSONB).
            filas_afectadas: Number of rows affected (default 0 for non-bulk actions).
            materia_id: Optional UUID of the associated course.
            impersonado_id: Optional UUID of the impersonated user.
            ip: Optional client IP address (IPv4 or IPv6 notation).
            user_agent: Optional HTTP User-Agent header value.

        Returns:
            The persisted AuditLog instance (with id and fecha_hora populated after flush).

        Raises:
            sqlalchemy.exc.IntegrityError: If FK constraints are violated.
            Exception: Any other DB-level error (propagated, not suppressed — fail loud).
        """
        entry = AuditLog(
            actor_id=actor_id,
            tenant_id=tenant_id,
            accion=accion,
            detalle=detalle,
            filas_afectadas=filas_afectadas,
            materia_id=materia_id,
            impersonado_id=impersonado_id,
            ip=ip,
            user_agent=user_agent,
        )
        self._session.add(entry)
        await self._session.flush()
        return entry

    # ---------------------------------------------------------------------- #
    # C-19 — Read-only extensions (D-01/D-02/D-03/D-04)
    # ---------------------------------------------------------------------- #

    async def list_log(
        self,
        tenant_id: uuid.UUID,
        *,
        offset: int = 0,
        limit: int = 200,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        materia_id: uuid.UUID | None = None,
        usuario_id: uuid.UUID | None = None,
        accion: str | None = None,
        materia_ids: list[uuid.UUID] | None = None,
    ) -> tuple[list[AuditLog], int]:
        """Retorna registros paginados de audit_log con filtros opcionales.

        El parámetro `materia_ids` se usa para aplicar el scope propio del
        COORDINADOR — si se provee, filtra solo registros de esas materias.
        El parámetro `materia_id` es un filtro adicional opcional de la request.

        D-04: límite máximo 500 aplicado aquí; el caller ya debe caparlo.

        Returns:
            tuple[list[AuditLog], int]: (registros, total)
        """
        limit = min(limit, 500)
        stmt = select(AuditLog).where(AuditLog.tenant_id == tenant_id)

        stmt = self._apply_common_filters(
            stmt,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            materia_id=materia_id,
            usuario_id=usuario_id,
            materia_ids=materia_ids,
        )
        if accion is not None:
            stmt = stmt.where(func.lower(AuditLog.accion) == accion.lower())

        # Total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await self._session.execute(count_stmt)
        total = total_result.scalar_one()

        # Paged results
        stmt = stmt.order_by(AuditLog.fecha_hora.desc()).offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all()), total

    async def metrics_acciones_por_dia(
        self,
        tenant_id: uuid.UUID,
        *,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        materia_ids: list[uuid.UUID] | None = None,
    ) -> list[dict]:
        """Agrupación COUNT(*) GROUP BY DATE(fecha_hora) — SQL puro, sin carga a memoria.

        D-02: aggregation in PostgreSQL.
        """
        stmt = (
            select(
                func.date(AuditLog.fecha_hora).label("fecha"),
                func.count().label("total"),
            )
            .where(AuditLog.tenant_id == tenant_id)
        )
        stmt = self._apply_common_filters(
            stmt,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            materia_ids=materia_ids,
        )
        stmt = stmt.group_by(func.date(AuditLog.fecha_hora)).order_by(func.date(AuditLog.fecha_hora))

        result = await self._session.execute(stmt)
        return [{"fecha": row.fecha, "total": row.total} for row in result.all()]

    async def metrics_comunicaciones_por_docente(
        self,
        tenant_id: uuid.UUID,
        *,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        materia_ids: list[uuid.UUID] | None = None,
    ) -> list[dict]:
        """Filtra acciones COMUNICACION_* y agrupa por actor_id + accion (estado).

        D-02: aggregation in PostgreSQL.
        """
        stmt = (
            select(
                AuditLog.actor_id,
                AuditLog.accion.label("estado_comunicacion"),
                func.count().label("total"),
            )
            .where(
                AuditLog.tenant_id == tenant_id,
                AuditLog.accion.like("COMUNICACION_%"),
            )
        )
        stmt = self._apply_common_filters(
            stmt,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            materia_ids=materia_ids,
        )
        stmt = stmt.group_by(AuditLog.actor_id, AuditLog.accion)

        result = await self._session.execute(stmt)
        return [
            {
                "actor_id": row.actor_id,
                "estado_comunicacion": row.estado_comunicacion,
                "total": row.total,
            }
            for row in result.all()
        ]

    async def metrics_interacciones_por_docente_materia(
        self,
        tenant_id: uuid.UUID,
        *,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        materia_ids: list[uuid.UUID] | None = None,
        usuario_id: uuid.UUID | None = None,
    ) -> list[dict]:
        """Agrupa por actor_id, materia_id, accion — todas las acciones.

        D-02: aggregation in PostgreSQL.
        """
        stmt = (
            select(
                AuditLog.actor_id,
                AuditLog.materia_id,
                AuditLog.accion,
                func.count().label("total"),
            )
            .where(AuditLog.tenant_id == tenant_id)
        )
        stmt = self._apply_common_filters(
            stmt,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            materia_ids=materia_ids,
            usuario_id=usuario_id,
        )
        stmt = stmt.group_by(AuditLog.actor_id, AuditLog.materia_id, AuditLog.accion)

        result = await self._session.execute(stmt)
        return [
            {
                "actor_id": row.actor_id,
                "materia_id": row.materia_id,
                "accion": row.accion,
                "total": row.total,
            }
            for row in result.all()
        ]

    async def latest_actions(
        self,
        tenant_id: uuid.UUID,
        *,
        limit: int = 200,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        materia_ids: list[uuid.UUID] | None = None,
        usuario_id: uuid.UUID | None = None,
    ) -> list[AuditLog]:
        """Últimas N acciones ordenadas por fecha_hora DESC.

        D-04: límite máximo 500.
        """
        limit = min(limit, 500)
        stmt = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
        stmt = self._apply_common_filters(
            stmt,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            materia_ids=materia_ids,
            usuario_id=usuario_id,
        )
        stmt = stmt.order_by(AuditLog.fecha_hora.desc()).limit(limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ---------------------------------------------------------------------- #
    # Private helpers
    # ---------------------------------------------------------------------- #

    @staticmethod
    def _apply_common_filters(
        stmt,
        *,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        materia_id: uuid.UUID | None = None,
        usuario_id: uuid.UUID | None = None,
        materia_ids: list[uuid.UUID] | None = None,
    ):
        """Aplica filtros comunes de fecha, materia y usuario a una query."""
        if fecha_desde is not None:
            stmt = stmt.where(AuditLog.fecha_hora >= fecha_desde)
        if fecha_hasta is not None:
            stmt = stmt.where(AuditLog.fecha_hora <= fecha_hasta)
        if materia_id is not None:
            stmt = stmt.where(AuditLog.materia_id == materia_id)
        if usuario_id is not None:
            stmt = stmt.where(AuditLog.actor_id == usuario_id)
        # D-03: scope propio COORDINADOR — filtra por lista de materia_ids
        if materia_ids is not None:
            if len(materia_ids) == 0:
                # Coordinador sin materias asignadas → sin resultados
                stmt = stmt.where(false())
            else:
                stmt = stmt.where(AuditLog.materia_id.in_(materia_ids))
        return stmt
