"""
app/models/mensajeria.py — Modelos de mensajería interna entre usuarios (C-20).

Tablas:
  hilos_mensaje      — hilo de conversación (asunto, creador, cerrado)
  mensajes_internos  — cada mensaje dentro del hilo (cuerpo, autor, leido_at)
  participantes_hilo — relación N:N hilo <-> usuario con UNIQUE(hilo_id, usuario_id)

Reglas de arquitectura:
  - tenant_id en toda tabla (row-level multi-tenancy, regla #9)
  - Soft delete en hilos y mensajes (regla #13 — audit append-only)
  - ParticipanteHilo no tiene soft delete (join table simple; se elimina hard si el
    hilo se elimina, pero el hilo solo se soft-deletes — ver regla de cascade en migración)
  - leido_at: NULL = no leído; non-null = timestamp de lectura (D4 del design.md)
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class HiloMensaje(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Hilo de mensajes internos entre usuarios del tenant.

    Contiene el asunto y el flag de cerrado. Los mensajes individuales
    se almacenan en MensajeInterno. Los participantes en ParticipanteHilo.
    """

    __tablename__ = "hilos_mensaje"

    asunto: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Asunto o título del hilo",
    )

    creado_por: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Usuario que creó el hilo (desde JWT, nunca del body)",
    )

    cerrado: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="Si True, no se admiten nuevos mensajes en este hilo",
    )


class MensajeInterno(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Mensaje individual dentro de un hilo de mensajería interna.

    leido_at es NULL hasta que el destinatario confirma lectura via
    PATCH /api/inbox/{hilo_id}/mensajes/{id}/leer.
    """

    __tablename__ = "mensajes_internos"

    hilo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hilos_mensaje.id"),
        nullable=False,
        index=True,
        comment="Hilo al que pertenece este mensaje",
    )

    autor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Usuario autor del mensaje (desde JWT, nunca del body)",
    )

    cuerpo: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Contenido del mensaje (texto plano)",
    )

    leido_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Timestamp de lectura (NULL = no leído). Individual por mensaje, no por hilo.",
    )


class ParticipanteHilo(Base):
    """Relación N:N entre hilos y usuarios participantes.

    UNIQUE(hilo_id, usuario_id) garantiza que un usuario no aparezca
    dos veces en el mismo hilo.

    No tiene mixins de soft delete ni timestamps — es una tabla de relación simple.
    """

    __tablename__ = "participantes_hilo"
    __table_args__ = (
        UniqueConstraint("hilo_id", "usuario_id", name="uq_participante_hilo_hilo_usuario"),
    )

    hilo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hilos_mensaje.id"),
        primary_key=True,
        nullable=False,
        comment="ID del hilo",
    )

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        primary_key=True,
        nullable=False,
        comment="ID del usuario participante",
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
        comment="Tenant de ambos participante y hilo (desnormalizado para row-level queries)",
    )
