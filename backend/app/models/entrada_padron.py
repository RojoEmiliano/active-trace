"""
app/models/entrada_padron.py — Modelo EntradaPadron: alumno en una versión del padrón (C-09).

EntradaPadron representa a un alumno dentro de una VersionPadron. El email se almacena
cifrado (AES-256-GCM); el lookup se realiza por email_lookup_hash (HMAC-SHA256).
El usuario_id puede ser NULL si el alumno aún no tiene cuenta en el sistema.

Tabla: entrada_padron
"""
from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import EncryptedString
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class EntradaPadron(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Alumno registrado en una versión del padrón.

    El email se cifra en reposo (AES-256-GCM). Para búsquedas determinísticas
    se usa email_lookup_hash (HMAC-SHA256 del email normalizado).

    El usuario_id es nullable: un alumno puede aparecer en el padrón antes de
    que se cree su cuenta de usuario en el sistema.
    """

    __tablename__ = "entrada_padron"
    __table_args__ = (
        Index("ix_entrada_padron_version", "version_id"),
        Index("ix_entrada_padron_tenant_hash", "tenant_id", "email_lookup_hash"),
        {"comment": "Entradas del padrón de alumnos por versión"},
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("version_padron.id"),
        nullable=False,
        comment="FK a la VersionPadron que contiene esta entrada",
    )
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=True,
        default=None,
        index=True,
        comment="FK al Usuario del sistema (NULL si el alumno aún no tiene cuenta)",
    )
    nombre: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Nombre del alumno (desnormalizado para histórico)",
    )
    apellidos: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Apellidos del alumno (desnormalizado para histórico)",
    )
    email: Mapped[str] = mapped_column(
        EncryptedString,
        nullable=False,
        comment="Email del alumno — cifrado AES-256-GCM",
    )
    email_lookup_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="HMAC-SHA256 del email normalizado — para búsquedas determinísticas",
    )
    comision: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        default=None,
        comment="Comisión o grupo del alumno (texto libre, opcional)",
    )
