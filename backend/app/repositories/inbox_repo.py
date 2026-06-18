"""
app/repositories/inbox_repo.py — Repositorio para mensajería interna (C-20).

Métodos:
  get_hilos_por_usuario    — lista hilos donde el usuario es participante (tenant-scoped)
  get_hilo_si_participante — retorna el hilo si el usuario es participante, None si no
  crear_hilo               — crea hilo + primer mensaje + participantes en una operación
  agregar_mensaje          — agrega un mensaje al hilo (autor desde JWT)
  marcar_leido             — setea leido_at = now() en un mensaje (idempotente)

Reglas de arquitectura:
  - tenant_id SIEMPRE desde el contexto del repositorio (nunca del body)
  - Todos los queries filtran por tenant_id y deleted_at IS NULL
  - Sin lógica de negocio — solo acceso a datos
  - Sin HTTPException — errores de dominio se propagan como None; el service decide
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mensajeria import HiloMensaje, MensajeInterno, ParticipanteHilo
from app.models.usuario import Usuario


class InboxRepository:
    """Repositorio tenant-scoped para mensajería interna."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    # ------------------------------------------------------------------
    # Queries de lectura
    # ------------------------------------------------------------------

    async def get_hilos_por_usuario(self, user_id: uuid.UUID) -> list[HiloMensaje]:
        """Retorna todos los hilos activos donde el usuario es participante.

        Filtra por tenant_id y excluye hilos soft-deleted.
        """
        stmt = (
            select(HiloMensaje)
            .join(
                ParticipanteHilo,
                and_(
                    ParticipanteHilo.hilo_id == HiloMensaje.id,
                    ParticipanteHilo.usuario_id == user_id,
                ),
            )
            .where(
                HiloMensaje.tenant_id == self._tenant_id,
                HiloMensaje.deleted_at.is_(None),
            )
            .order_by(HiloMensaje.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_hilo_si_participante(
        self,
        hilo_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> HiloMensaje | None:
        """Retorna el hilo si el usuario es participante del mismo en este tenant.

        Retorna None si el hilo no existe, está soft-deleted, pertenece a otro
        tenant, o el usuario no es participante.
        """
        stmt = (
            select(HiloMensaje)
            .join(
                ParticipanteHilo,
                and_(
                    ParticipanteHilo.hilo_id == HiloMensaje.id,
                    ParticipanteHilo.usuario_id == user_id,
                ),
            )
            .where(
                HiloMensaje.id == hilo_id,
                HiloMensaje.tenant_id == self._tenant_id,
                HiloMensaje.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_mensajes_con_autores(
        self, hilo_id: uuid.UUID
    ) -> list[tuple[MensajeInterno, str | None, str | None]]:
        """Retorna los mensajes del hilo con nombre/apellidos del autor (LEFT JOIN usuario)."""
        stmt = (
            select(MensajeInterno, Usuario.nombre, Usuario.apellidos)
            .join(Usuario, MensajeInterno.autor_id == Usuario.id, isouter=True)
            .where(
                MensajeInterno.hilo_id == hilo_id,
                MensajeInterno.tenant_id == self._tenant_id,
                MensajeInterno.deleted_at.is_(None),
            )
            .order_by(MensajeInterno.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [(row[0], row[1], row[2]) for row in result]

    async def get_mensajes_del_hilo(self, hilo_id: uuid.UUID) -> list[MensajeInterno]:
        """Retorna todos los mensajes activos de un hilo, ordenados por fecha."""
        stmt = (
            select(MensajeInterno)
            .where(
                MensajeInterno.hilo_id == hilo_id,
                MensajeInterno.tenant_id == self._tenant_id,
                MensajeInterno.deleted_at.is_(None),
            )
            .order_by(MensajeInterno.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_mensaje_del_hilo(
        self,
        hilo_id: uuid.UUID,
        mensaje_id: uuid.UUID,
    ) -> MensajeInterno | None:
        """Retorna un mensaje específico dentro de un hilo (tenant-scoped)."""
        stmt = select(MensajeInterno).where(
            MensajeInterno.id == mensaje_id,
            MensajeInterno.hilo_id == hilo_id,
            MensajeInterno.tenant_id == self._tenant_id,
            MensajeInterno.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_no_leidos(self, hilo_id: uuid.UUID) -> int:
        """Retorna la cantidad de mensajes no leídos en un hilo."""
        mensajes = await self.get_mensajes_del_hilo(hilo_id)
        return sum(1 for m in mensajes if m.leido_at is None)

    # ------------------------------------------------------------------
    # Operaciones de escritura
    # ------------------------------------------------------------------

    async def crear_hilo(
        self,
        creador_id: uuid.UUID,
        asunto: str,
        cuerpo: str,
        destinatarios: list[uuid.UUID],
    ) -> tuple[HiloMensaje, MensajeInterno]:
        """Crea un nuevo hilo con su primer mensaje y los participantes.

        El creador siempre se agrega como participante.
        Retorna (hilo, primer_mensaje).
        """
        # Crear el hilo
        hilo = HiloMensaje(
            tenant_id=self._tenant_id,
            asunto=asunto,
            creado_por=creador_id,
            cerrado=False,
        )
        self._session.add(hilo)
        await self._session.flush()  # necesitamos el id del hilo

        # Crear el primer mensaje
        mensaje = MensajeInterno(
            tenant_id=self._tenant_id,
            hilo_id=hilo.id,
            autor_id=creador_id,
            cuerpo=cuerpo,
        )
        self._session.add(mensaje)

        # Agregar participantes (creador + destinatarios, sin duplicados)
        participantes_ids = set(destinatarios) | {creador_id}
        for uid in participantes_ids:
            participante = ParticipanteHilo(
                hilo_id=hilo.id,
                usuario_id=uid,
                tenant_id=self._tenant_id,
            )
            self._session.add(participante)

        await self._session.flush()
        return hilo, mensaje

    async def agregar_mensaje(
        self,
        hilo_id: uuid.UUID,
        autor_id: uuid.UUID,
        cuerpo: str,
    ) -> MensajeInterno:
        """Agrega un nuevo mensaje a un hilo existente.

        No verifica autorización — el service debe llamar get_hilo_si_participante
        antes de invocar este método.
        """
        mensaje = MensajeInterno(
            tenant_id=self._tenant_id,
            hilo_id=hilo_id,
            autor_id=autor_id,
            cuerpo=cuerpo,
        )
        self._session.add(mensaje)
        await self._session.flush()
        return mensaje

    async def marcar_leido(
        self,
        hilo_id: uuid.UUID,
        mensaje_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> MensajeInterno | None:
        """Marca un mensaje como leído (idempotente).

        Si ya está leído, no cambia leido_at.
        Retorna el mensaje actualizado, o None si no existe en el hilo de este tenant.
        El caller (service) es responsable de manejar el None.
        """
        mensaje = await self.get_mensaje_del_hilo(hilo_id, mensaje_id)
        if mensaje is None:
            return None
        if mensaje.leido_at is None:
            mensaje.leido_at = datetime.now(UTC)
            self._session.add(mensaje)
            await self._session.flush()
        return mensaje
