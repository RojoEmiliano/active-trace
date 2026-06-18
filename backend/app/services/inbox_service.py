"""
app/services/inbox_service.py — Servicio de bandeja de mensajes interna (C-20).

Implementa:
  - listar_hilos:    lista hilos del usuario con mensajes y conteo no-leídos
  - crear_hilo:      crea hilo + primer mensaje + participantes
  - responder_hilo:  agrega mensaje a hilo existente (verificando participación)
  - marcar_leido:    marca un mensaje como leído (idempotente)

Reglas de arquitectura:
  - tenant_id SIEMPRE desde el JWT (pasado al servicio como argumento)
  - Autorización por participación: D5 del design.md (sin permiso RBAC extra)
  - Flujo: Router → Service → Repository → Model
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.inbox_repo import InboxRepository
from app.schemas.inbox import (
    HiloCreateRequest,
    HiloResponse,
    MensajeCreateRequest,
    MensajeResponse,
)


class InboxService:
    """Servicio de bandeja de mensajes interna del tenant."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = InboxRepository(session, tenant_id)

    async def listar_hilos(self, user_id: uuid.UUID) -> list[HiloResponse]:
        """Lista todos los hilos activos donde el usuario es participante.

        Cada hilo incluye sus mensajes ordenados por fecha y el conteo de no leídos.
        """
        hilos = await self._repo.get_hilos_por_usuario(user_id)
        result = []
        for hilo in hilos:
            mensajes_con_autores = await self._repo.get_mensajes_con_autores(hilo.id)
            no_leidos = sum(1 for m, _, _ in mensajes_con_autores if m.leido_at is None)
            mensajes_resp = [
                MensajeResponse(
                    id=m.id,
                    hilo_id=m.hilo_id,
                    autor_id=m.autor_id,
                    autor_nombre=nombre,
                    autor_apellidos=apellidos,
                    cuerpo=m.cuerpo,
                    leido_at=m.leido_at,
                    created_at=m.created_at,
                )
                for m, nombre, apellidos in mensajes_con_autores
            ]
            result.append(
                HiloResponse(
                    id=hilo.id,
                    asunto=hilo.asunto,
                    creado_por=hilo.creado_por,
                    cerrado=hilo.cerrado,
                    created_at=hilo.created_at,
                    mensajes=mensajes_resp,
                    no_leidos=no_leidos,
                )
            )
        return result

    async def crear_hilo(
        self,
        user_id: uuid.UUID,
        datos: HiloCreateRequest,
    ) -> HiloResponse:
        """Crea un nuevo hilo con el primer mensaje y los participantes.

        El creador (user_id del JWT) siempre es participante.
        """
        hilo, primer_mensaje = await self._repo.crear_hilo(
            creador_id=user_id,
            asunto=datos.asunto,
            cuerpo=datos.cuerpo,
            destinatarios=datos.destinatarios,
        )
        return HiloResponse(
            id=hilo.id,
            asunto=hilo.asunto,
            creado_por=hilo.creado_por,
            cerrado=hilo.cerrado,
            created_at=hilo.created_at,
            mensajes=[
                MensajeResponse(
                    id=primer_mensaje.id,
                    hilo_id=primer_mensaje.hilo_id,
                    autor_id=primer_mensaje.autor_id,
                    cuerpo=primer_mensaje.cuerpo,
                    leido_at=primer_mensaje.leido_at,
                    created_at=primer_mensaje.created_at,
                )
            ],
            no_leidos=1,
        )

    async def responder_hilo(
        self,
        hilo_id: uuid.UUID,
        user_id: uuid.UUID,
        datos: MensajeCreateRequest,
    ) -> MensajeResponse:
        """Agrega un mensaje al hilo.

        Verifica que el usuario es participante (D5).
        Verifica que el hilo no está cerrado.
        """
        hilo = await self._repo.get_hilo_si_participante(hilo_id, user_id)
        if hilo is None:
            raise HTTPException(status_code=403, detail="No sos participante de este hilo")
        if hilo.cerrado:
            raise HTTPException(
                status_code=422,
                detail="El hilo está cerrado y no acepta más mensajes",
            )

        mensaje = await self._repo.agregar_mensaje(
            hilo_id=hilo_id,
            autor_id=user_id,
            cuerpo=datos.cuerpo,
        )
        return MensajeResponse(
            id=mensaje.id,
            hilo_id=mensaje.hilo_id,
            autor_id=mensaje.autor_id,
            cuerpo=mensaje.cuerpo,
            leido_at=mensaje.leido_at,
            created_at=mensaje.created_at,
        )

    async def marcar_leido(
        self,
        hilo_id: uuid.UUID,
        mensaje_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> MensajeResponse:
        """Marca un mensaje como leído (idempotente).

        Verifica que el usuario es participante del hilo (D5).
        Si el mensaje ya estaba leído, retorna sin cambios.
        """
        hilo = await self._repo.get_hilo_si_participante(hilo_id, user_id)
        if hilo is None:
            raise HTTPException(status_code=403, detail="No sos participante de este hilo")

        mensaje = await self._repo.marcar_leido(hilo_id, mensaje_id, user_id)
        if mensaje is None:
            raise HTTPException(status_code=404, detail="Mensaje no encontrado en el hilo")
        return MensajeResponse(
            id=mensaje.id,
            hilo_id=mensaje.hilo_id,
            autor_id=mensaje.autor_id,
            cuerpo=mensaje.cuerpo,
            leido_at=mensaje.leido_at,
            created_at=mensaje.created_at,
        )
