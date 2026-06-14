"""
app/services/tarea_service.py — Servicio de negocio para tareas internas (C-16).

Implementa:
  - crear_tarea: estado inicial Pendiente + auditoría TAREA_CREAR
  - cambiar_estado: máquina de estados con TRANSICIONES_VALIDAS + SELECT FOR UPDATE
  - delegar_tarea: actualiza asignado_a (asignado_por inmutable) + auditoría TAREA_DELEGAR
  - agregar_comentario: append-only con autor_id desde sesión
  - mis_tareas: listado propio por asignado_a = usuario_sesion
  - listar_todas: vista global con filtros (COORDINADOR/ADMIN)

Constante del módulo:
  TRANSICIONES_VALIDAS — define las transiciones permitidas (D1/D2 del design.md)

Reglas duras:
  - Identidad SIEMPRE desde sesión (actor_id, asignado_por)
  - tenant_id desde el contexto del repositorio
  - Fail-closed: transición inválida → InvalidTransitionError (422)
  - Delegación a otro tenant → HTTPException 422
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models.tarea import EstadoTarea, Tarea, ComentarioTarea
from app.repositories.tarea_repo import ComentarioTareaRepository, TareaRepository
from app.schemas.tarea import (
    ComentarioListResponse,
    ComentarioResponse,
    TareaCreate,
    TareaListResponse,
    TareaResponse,
)

# ---------------------------------------------------------------------------
# Máquina de estados (D1 + D2 del design.md)
# ---------------------------------------------------------------------------

TRANSICIONES_VALIDAS: dict[EstadoTarea, set[EstadoTarea]] = {
    EstadoTarea.pendiente: {EstadoTarea.en_progreso, EstadoTarea.cancelada},
    EstadoTarea.en_progreso: {EstadoTarea.resuelta, EstadoTarea.cancelada, EstadoTarea.pendiente},
    EstadoTarea.resuelta: set(),
    EstadoTarea.cancelada: set(),
}


class InvalidTransitionError(Exception):
    """Transición de estado inválida según la máquina de estados."""

    def __init__(self, desde: EstadoTarea, hacia: EstadoTarea) -> None:
        super().__init__(f"Transición inválida: {desde.value} → {hacia.value}")
        self.desde = desde
        self.hacia = hacia


class TareaService:
    """Servicio de negocio para el módulo de tareas internas.

    Toda la lógica de dominio vive aquí.
    Los repositories se usan para acceso a DB.
    Los routers usan este servicio.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = TareaRepository(session, tenant_id)
        self._comentario_repo = ComentarioTareaRepository(session, tenant_id)

    # ------------------------------------------------------------------
    # Crear tarea
    # ------------------------------------------------------------------

    async def crear_tarea(
        self,
        body: TareaCreate,
        actor_id: uuid.UUID,
    ) -> Tarea:
        """Crea una tarea interna.

        - asignado_por = actor_id (sesión, inmutable)
        - Valida que asignado_a pertenece al mismo tenant
        - Lanza auditoría TAREA_CREAR
        """
        await self._validar_usuario_mismo_tenant(body.asignado_a)

        tarea = await self._repo.create(
            titulo=body.titulo,
            descripcion=body.descripcion,
            asignado_a=body.asignado_a,
            asignado_por=actor_id,
            materia_id=body.materia_id,
            contexto_id=body.contexto_id,
        )

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="TAREA_CREAR",
            detalle={"tarea_id": str(tarea.id)},
            materia_id=body.materia_id,
        )

        return tarea

    # ------------------------------------------------------------------
    # Cambiar estado
    # ------------------------------------------------------------------

    async def cambiar_estado(
        self,
        tarea_id: uuid.UUID,
        nuevo_estado: EstadoTarea,
        actor_id: uuid.UUID,
    ) -> Tarea:
        """Cambia el estado de una tarea según TRANSICIONES_VALIDAS.

        Usa SELECT FOR UPDATE para prevenir condición de carrera (D4).
        """
        tarea = await self._repo.get_by_id_for_update(tarea_id)
        if tarea is None:
            raise HTTPException(status_code=404, detail="Tarea no encontrada")

        estado_anterior = tarea.estado

        if nuevo_estado not in TRANSICIONES_VALIDAS.get(estado_anterior, set()):
            raise InvalidTransitionError(estado_anterior, nuevo_estado)

        tarea = await self._repo.update_estado(tarea, nuevo_estado)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="TAREA_ESTADO_CAMBIAR",
            detalle={
                "tarea_id": str(tarea_id),
                "estado_anterior": estado_anterior.value,
                "estado_nuevo": nuevo_estado.value,
            },
            materia_id=tarea.materia_id,
        )

        return tarea

    # ------------------------------------------------------------------
    # Delegar tarea
    # ------------------------------------------------------------------

    async def delegar_tarea(
        self,
        tarea_id: uuid.UUID,
        nuevo_asignado_a: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> Tarea:
        """Delega una tarea a otro usuario del mismo tenant.

        - Valida que la tarea no está Resuelta (409)
        - Valida que nuevo_asignado_a pertenece al mismo tenant (422)
        - asignado_por permanece inmutable (D3)
        """
        tarea = await self._repo.get_by_id(tarea_id)
        if tarea is None:
            raise HTTPException(status_code=404, detail="Tarea no encontrada")

        if tarea.estado == EstadoTarea.resuelta:
            raise HTTPException(
                status_code=409,
                detail="No se puede reasignar una tarea en estado Resuelta",
            )

        await self._validar_usuario_mismo_tenant(nuevo_asignado_a)

        asignado_anterior = tarea.asignado_a
        tarea = await self._repo.update_asignado(tarea, nuevo_asignado_a)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="TAREA_DELEGAR",
            detalle={
                "tarea_id": str(tarea_id),
                "asignado_anterior": str(asignado_anterior),
                "asignado_nuevo": str(nuevo_asignado_a),
            },
            materia_id=tarea.materia_id,
        )

        return tarea

    # ------------------------------------------------------------------
    # Agregar comentario
    # ------------------------------------------------------------------

    async def agregar_comentario(
        self,
        tarea_id: uuid.UUID,
        texto: str,
        autor_id: uuid.UUID,
    ) -> ComentarioTarea:
        """Agrega un comentario a una tarea existente del tenant.

        - Verifica que la tarea existe en el tenant (404 si no)
        - autor_id viene de la sesión
        """
        tarea = await self._repo.get_by_id(tarea_id)
        if tarea is None:
            raise HTTPException(status_code=404, detail="Tarea no encontrada")

        comentario = await self._comentario_repo.create(
            tarea_id=tarea_id,
            autor_id=autor_id,
            texto=texto,
        )
        return comentario

    # ------------------------------------------------------------------
    # Listados
    # ------------------------------------------------------------------

    async def mis_tareas(
        self,
        usuario_id: uuid.UUID,
        *,
        estado: EstadoTarea | None = None,
        materia_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> TareaListResponse:
        """Listado propio: solo tareas donde asignado_a = usuario_sesion."""
        items, total = await self._repo.list_by_asignado(
            asignado_a=usuario_id,
            estado=estado,
            materia_id=materia_id,
            page=page,
            page_size=page_size,
        )
        return TareaListResponse(
            items=[TareaResponse.model_validate(t) for t in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def listar_todas(
        self,
        *,
        asignado_a: uuid.UUID | None = None,
        asignado_por: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        estado: EstadoTarea | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> TareaListResponse:
        """Vista global del tenant (COORDINADOR/ADMIN)."""
        items, total = await self._repo.list_all(
            asignado_a=asignado_a,
            asignado_por=asignado_por,
            materia_id=materia_id,
            estado=estado,
            q=q,
            page=page,
            page_size=page_size,
        )
        return TareaListResponse(
            items=[TareaResponse.model_validate(t) for t in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def listar_comentarios(
        self,
        tarea_id: uuid.UUID,
    ) -> ComentarioListResponse:
        """Lista comentarios de una tarea en orden cronológico."""
        tarea = await self._repo.get_by_id(tarea_id)
        if tarea is None:
            raise HTTPException(status_code=404, detail="Tarea no encontrada")

        comentarios = await self._comentario_repo.list_by_tarea(tarea_id)
        return ComentarioListResponse(
            items=[ComentarioResponse.model_validate(c) for c in comentarios],
            total=len(comentarios),
        )

    # ------------------------------------------------------------------
    # Helpers privados
    # ------------------------------------------------------------------

    async def _validar_usuario_mismo_tenant(self, usuario_id: uuid.UUID) -> None:
        """Valida que el usuario pertenece al tenant del servicio."""
        from sqlalchemy import select
        from app.models.usuario import Usuario

        stmt = select(Usuario).where(
            Usuario.tenant_id == self._tenant_id,
            Usuario.id == usuario_id,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        usuario = result.scalar_one_or_none()
        if usuario is None:
            raise HTTPException(
                status_code=422,
                detail="El usuario no pertenece al tenant o no existe",
            )
