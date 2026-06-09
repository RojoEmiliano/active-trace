"""
workers/comunicaciones_worker.py — Worker asíncrono de despacho de comunicaciones (C-12).

Ciclo de vida por iteración:
  1. Recovery: detecta mensajes en Enviando bloqueados > 10 min (worker caído)
     → resetea a Pendiente (si intentos < MAX_RETRIES) o Fallido.
  2. Procesamiento: SELECT FOR UPDATE SKIP LOCKED sobre mensajes en Enviando.
     → llama IEmailSender.send → marca Enviado + registra audit.
     → si falla: incrementa intentos; si >= MAX_RETRIES → Fallido.

MAX_RETRIES = 3 (constante fija en MVP, ver design OQ-2).
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.core.database import get_session_factory
from app.models.comunicacion import ComunicacionEstado
from app.repositories.comunicacion_repo import ComunicacionRepository
from app.services.comunicacion_service import MAX_RETRIES
from workers.email_sender import IEmailSender

logger = logging.getLogger(__name__)

_RECOVERY_WINDOW_MINUTES = 10


class ComunicacionesWorker:
    """Worker que procesa la cola de comunicaciones salientes."""

    def __init__(self, email_sender: IEmailSender, interval_seconds: int = 30) -> None:
        self._sender = email_sender
        self._interval = interval_seconds
        self._running = False

    async def run_once(self, session: AsyncSession) -> None:
        """Ejecuta un ciclo completo: recovery + procesamiento."""
        await self._recovery(session)
        await self._procesar_enviando(session)

    async def start(self, session_factory) -> None:
        """Loop infinito — se lanza como asyncio.create_task en startup."""
        self._running = True
        while self._running:
            try:
                async with session_factory() as session:
                    async with session.begin():
                        await self.run_once(session)
            except Exception:
                logger.exception("Error en ciclo del worker de comunicaciones")
            await asyncio.sleep(self._interval)

    def stop(self) -> None:
        self._running = False

    # ------------------------------------------------------------------
    # Recovery (D-design: mensajes bloqueados por worker caído)
    # ------------------------------------------------------------------

    async def _recovery(self, session: AsyncSession) -> None:
        repo = ComunicacionRepository(session)
        cutoff = datetime.now(UTC) - timedelta(minutes=_RECOVERY_WINDOW_MINUTES)
        bloqueados = await repo.get_enviando_bloqueados(cutoff)

        for c in bloqueados:
            if c.intentos >= MAX_RETRIES:
                await repo.update_estado(c, ComunicacionEstado.fallido)
                logger.warning(
                    "Comunicacion marcada Fallido por recovery",
                    extra={"id": str(c.id), "tenant_id": str(c.tenant_id)},
                )
            else:
                await repo.update_estado(c, ComunicacionEstado.pendiente)
                logger.info(
                    "Comunicacion reseteada a Pendiente por recovery",
                    extra={"id": str(c.id), "intentos": c.intentos},
                )

    # ------------------------------------------------------------------
    # Procesamiento
    # ------------------------------------------------------------------

    async def _procesar_enviando(self, session: AsyncSession) -> None:
        repo = ComunicacionRepository(session)
        mensajes = await repo.get_enviando_activos()

        for c in mensajes:
            await self._despachar(session, repo, c)

    async def _despachar(self, session: AsyncSession, repo: ComunicacionRepository, c) -> None:
        try:
            await self._sender.send(c.destinatario, c.asunto, c.cuerpo)
            now = datetime.now(UTC)
            await repo.update_estado(c, ComunicacionEstado.enviado, enviado_at=now)
            await audit(
                session,
                actor_id=c.enviado_por_id,
                tenant_id=c.tenant_id,
                accion="COMUNICACION_ENVIAR",
                detalle={
                    "comunicacion_id": str(c.id),
                    "lote_id": str(c.lote_id),
                    "destinatario_hash": _hash_destinatario(c.destinatario),
                },
                materia_id=c.materia_id,
            )
            logger.info("Email enviado", extra={"id": str(c.id)})
        except Exception:
            await repo.increment_intentos(c)
            if c.intentos >= MAX_RETRIES:
                await repo.update_estado(c, ComunicacionEstado.fallido)
                logger.error(
                    "Comunicacion marcada Fallido tras 3 intentos",
                    extra={"id": str(c.id)},
                )
            else:
                logger.warning(
                    "Intento fallido de despacho",
                    extra={"id": str(c.id), "intentos": c.intentos},
                )


def _hash_destinatario(email: str) -> str:
    return hashlib.sha256(email.encode()).hexdigest()
