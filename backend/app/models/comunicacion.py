"""
app/models/comunicacion.py — Modelo Comunicacion: cola de emails salientes a alumnos (C-12).

Historial y estado de los mensajes enviados desde el sistema.
El campo `destinatario` está cifrado con AES-256 (PII del alumno).

Tabla: comunicaciones
Flujo de estados (RN-15):
    Pendiente → Enviando → Enviado
                         → Fallido
    Pendiente → Cancelado
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import EncryptedString
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class ComunicacionEstado(str, enum.Enum):
    pendiente = "Pendiente"
    enviando = "Enviando"
    enviado = "Enviado"
    fallido = "Fallido"
    cancelado = "Cancelado"


# Tabla de transiciones válidas (RN-15)
_TRANSICIONES_VALIDAS: dict[ComunicacionEstado, set[ComunicacionEstado]] = {
    ComunicacionEstado.pendiente: {ComunicacionEstado.enviando, ComunicacionEstado.cancelado},
    ComunicacionEstado.enviando: {ComunicacionEstado.enviado, ComunicacionEstado.fallido},
    ComunicacionEstado.enviado: set(),
    ComunicacionEstado.fallido: set(),
    ComunicacionEstado.cancelado: set(),
}


def transicion_es_valida(desde: ComunicacionEstado, hacia: ComunicacionEstado) -> bool:
    return hacia in _TRANSICIONES_VALIDAS.get(desde, set())


class Comunicacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Mensaje saliente a un alumno.

    lote_id agrupa envíos masivos de una misma acción.
    destinatario está cifrado (AES-256) — nunca se filtra por este campo.
    Búsquedas usan (tenant_id, lote_id, estado, materia_id).
    """

    __tablename__ = "comunicaciones"
    __table_args__ = (
        Index("ix_comunicaciones_tenant_lote_estado", "tenant_id", "lote_id", "estado"),
        Index("ix_comunicaciones_enviado_por", "enviado_por_id"),
        {"comment": "Cola de emails salientes a alumnos con estados RN-15"},
    )

    enviado_por_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Usuario que originó el envío",
    )
    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="Materia en contexto del envío",
    )
    destinatario: Mapped[str] = mapped_column(
        EncryptedString(512),
        nullable=False,
        comment="Email del alumno — cifrado AES-256",
    )
    asunto: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Asunto del mensaje",
    )
    cuerpo: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Cuerpo del mensaje en texto plano o HTML básico",
    )
    estado: Mapped[ComunicacionEstado] = mapped_column(
        Enum(ComunicacionEstado, name="comunicacion_estado", create_type=False),
        nullable=False,
        default=ComunicacionEstado.pendiente,
        comment="Estado RN-15: Pendiente→Enviando→Enviado/Fallido o Pendiente→Cancelado",
    )
    lote_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False,
        comment="UUID que agrupa todos los mensajes de un envío masivo",
    )
    intentos: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="Número de intentos de despacho (máx 3 antes de Fallido)",
    )
    enviado_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Timestamp del despacho exitoso (NULL hasta que pase a Enviado)",
    )
