"""
app/repositories/tarea_repo.py — Repositorios para tareas internas (C-16).

Repositorios:
  TareaRepository       — CRUD sobre Tarea, siempre tenant-scoped
  ComentarioTareaRepository — append + list sobre ComentarioTarea

Reglas duras:
  - tenant_id en TODOS los queries por defecto (RN del proyecto)
  - SELECT FOR UPDATE en lectura previa a cambio de estado (D4 del design.md)
  - Soft delete: deleted_at (nunca hard delete)
  - Sin lógica de negocio — solo acceso a DB
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tarea import ComentarioTarea, EstadoTarea, Tarea


class TareaRepository:
    """Repositorio tenant-scoped para la entidad Tarea.

    Todos los métodos filtran por tenant_id y deleted_at IS NULL por defecto.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    async def create(
        self,
        titulo: str,
        descripcion: str | None,
        asignado_a: uuid.UUID,
        asignado_por: uuid.UUID,
        materia_id: uuid.UUID | None = None,
        contexto_id: uuid.UUID | None = None,
    ) -> Tarea:
        """Crea una nueva Tarea en estado Pendiente."""
        tarea = Tarea(
            tenant_id=self._tenant_id,
            titulo=titulo,
            descripcion=descripcion,
            asignado_a=asignado_a,
            asignado_por=asignado_por,
            estado=EstadoTarea.pendiente,
            materia_id=materia_id,
            contexto_id=contexto_id,
        )
        self._session.add(tarea)
        await self._session.flush()
        return tarea

    async def update_estado(self, tarea: Tarea, nuevo_estado: EstadoTarea) -> Tarea:
        """Actualiza el estado de una tarea (usar después de SELECT FOR UPDATE)."""
        tarea.estado = nuevo_estado
        self._session.add(tarea)
        await self._session.flush()
        return tarea

    async def update_asignado(self, tarea: Tarea, nuevo_asignado_a: uuid.UUID) -> Tarea:
        """Actualiza el campo asignado_a (delegación)."""
        tarea.asignado_a = nuevo_asignado_a
        self._session.add(tarea)
        await self._session.flush()
        return tarea

    async def soft_delete(self, tarea_id: uuid.UUID) -> bool:
        """Soft delete: establece deleted_at al timestamp actual."""
        tarea = await self.get_by_id(tarea_id)
        if tarea is None:
            return False
        tarea.deleted_at = datetime.now(timezone.utc)
        self._session.add(tarea)
        await self._session.flush()
        return True

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------

    async def get_by_id(self, tarea_id: uuid.UUID) -> Tarea | None:
        """Obtiene una tarea por ID, tenant-scoped, sin FOR UPDATE."""
        stmt = select(Tarea).where(
            Tarea.tenant_id == self._tenant_id,
            Tarea.id == tarea_id,
            Tarea.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, tarea_id: uuid.UUID) -> Tarea | None:
        """Obtiene una tarea con SELECT FOR UPDATE (para cambios de estado)."""
        stmt = (
            select(Tarea)
            .where(
                Tarea.tenant_id == self._tenant_id,
                Tarea.id == tarea_id,
                Tarea.deleted_at.is_(None),
            )
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_asignado(
        self,
        asignado_a: uuid.UUID,
        *,
        estado: EstadoTarea | None = None,
        materia_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Tarea], int]:
        """Listado de tareas asignadas a un usuario. Devuelve (items, total)."""
        base = select(Tarea).where(
            Tarea.tenant_id == self._tenant_id,
            Tarea.asignado_a == asignado_a,
            Tarea.deleted_at.is_(None),
        )
        if estado is not None:
            base = base.where(Tarea.estado == estado)
        if materia_id is not None:
            base = base.where(Tarea.materia_id == materia_id)

        # Total
        count_stmt = select(func.count()).select_from(base.subquery())
        total_result = await self._session.execute(count_stmt)
        total = total_result.scalar_one()

        # Paginación
        stmt = base.order_by(Tarea.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self._session.execute(stmt)
        items = list(result.scalars().all())

        return items, total

    async def list_all(
        self,
        *,
        asignado_a: uuid.UUID | None = None,
        asignado_por: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        estado: EstadoTarea | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Tarea], int]:
        """Vista global: todas las tareas del tenant con filtros. Devuelve (items, total)."""
        base = select(Tarea).where(
            Tarea.tenant_id == self._tenant_id,
            Tarea.deleted_at.is_(None),
        )
        if asignado_a is not None:
            base = base.where(Tarea.asignado_a == asignado_a)
        if asignado_por is not None:
            base = base.where(Tarea.asignado_por == asignado_por)
        if materia_id is not None:
            base = base.where(Tarea.materia_id == materia_id)
        if estado is not None:
            base = base.where(Tarea.estado == estado)
        if q is not None and q.strip():
            base = base.where(Tarea.descripcion.ilike(f"%{q.strip()}%"))

        # Total
        count_stmt = select(func.count()).select_from(base.subquery())
        total_result = await self._session.execute(count_stmt)
        total = total_result.scalar_one()

        # Paginación
        stmt = base.order_by(Tarea.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self._session.execute(stmt)
        items = list(result.scalars().all())

        return items, total


class ComentarioTareaRepository:
    """Repositorio append-only para ComentarioTarea.

    Solo expone create y list_by_tarea.
    Sin update, sin delete (D4 del design.md — comentarios inmutables).
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def create(
        self,
        tarea_id: uuid.UUID,
        autor_id: uuid.UUID,
        texto: str,
    ) -> ComentarioTarea:
        """Crea un comentario asociado a una tarea."""
        comentario = ComentarioTarea(
            tenant_id=self._tenant_id,
            tarea_id=tarea_id,
            autor_id=autor_id,
            texto=texto,
        )
        self._session.add(comentario)
        await self._session.flush()
        return comentario

    async def list_by_tarea(self, tarea_id: uuid.UUID) -> list[ComentarioTarea]:
        """Lista comentarios de una tarea en orden cronológico ascendente."""
        stmt = (
            select(ComentarioTarea)
            .where(
                ComentarioTarea.tenant_id == self._tenant_id,
                ComentarioTarea.tarea_id == tarea_id,
            )
            .order_by(ComentarioTarea.creado_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
