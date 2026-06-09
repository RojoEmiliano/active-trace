"""
workers/email_sender.py — Abstracción de envío de emails (D6 — IEmailSender).

Protocolo `IEmailSender` + implementación `N8NEmailSender` (POST a webhook N8N).
Permite swappear el proveedor de envío sin cambiar el dominio.

Para tests: mockear `IEmailSender` directamente.
"""
from __future__ import annotations

import logging
from typing import Protocol

import httpx

logger = logging.getLogger(__name__)


class IEmailSender(Protocol):
    async def send(self, destinatario: str, asunto: str, cuerpo: str) -> None:
        """Despacha un email. Lanza excepción si falla."""
        ...


class N8NEmailSender:
    """Despacha emails via webhook N8N (arquitectura §5.1)."""

    def __init__(self, webhook_url: str) -> None:
        if not webhook_url:
            raise ValueError("N8N webhook URL no configurado (N8N_WEBHOOK_URL)")
        self._webhook_url = webhook_url

    async def send(self, destinatario: str, asunto: str, cuerpo: str) -> None:
        payload = {"to": destinatario, "subject": asunto, "body": cuerpo}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(self._webhook_url, json=payload)
            resp.raise_for_status()
        logger.info("Email despachado via N8N", extra={"destinatario_len": len(destinatario)})
