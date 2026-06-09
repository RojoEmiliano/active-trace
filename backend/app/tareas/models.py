"""
app/tareas/models.py — Modelos SQLAlchemy para tareas internas (C-16).

Entidades:
  - EstadoTarea (enum): Pendiente | En progreso | Resuelta | Cancelada
  - Tarea: tarea interna asignada entre docentes del tenant
  - ComentarioTarea: hilo append-only asociado a una Tarea (sin soft delete)

Reglas duras:
  - tenant_id en todas las tablas (TenantMixin)
  - soft delete solo en Tarea (deleted_at)
  - ComentarioTarea es append-only — sin deleted_at
  - asignado_por es inmutable post-creación (D3 del design.md)
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class EstadoTarea(str, enum.Enum):
    pendiente = "Pendiente"
    en_progreso = "En progreso"
    resuelta = "Resuelta"
    cancelada = "Cancelada"


class Tarea(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Tarea interna del tenant con máquina de estados.

    asignado_a: destinatario actual de la tarea.
    asignado_por: creador original (inmutable, regla D3).
    materia_id: opcional — null indica tarea institucional.
    contexto_id: referencia opaca a otra entidad del dominio (sin FK real).
    """

    __tablename__ = "tarea"
    __table_args__ = (
        Index("ix_tarea_tenant_asignado_a", "tenant_id", "asignado_a"),
        Index("ix_tarea_tenant_estado", "tenant_id", "estado"),
        Index("ix_tarea_tenant_materia", "tenant_id", "materia_id"),
        {"comment": "Tareas internas del tenant con máquina de estados"},
    )

    titulo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Título breve de la tarea",
    )
    descripcion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Descripción detallada (opcional)",
    )
    asignado_a: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Usuario destinatario actual de la tarea",
    )
    asignado_por: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Creador original de la tarea (inmutable)",
    )
    estado: Mapped[EstadoTarea] = mapped_column(
        Enum(EstadoTarea, name="tarea_estado", create_type=False),
        nullable=False,
        default=EstadoTarea.pendiente,
        comment="Estado actual según la máquina de estados del módulo",
    )
    materia_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("materia.id"),
        nullable=True,
        comment="Materia relacionada (null = tarea institucional)",
    )
    contexto_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True,
        comment="Referencia opaca a otra entidad del dominio (sin FK)",
    )

    # Relaciones (solo para joins; no cargar automáticamente)
    usuario_asignado: Mapped["Usuario"] = relationship(
        "Usuario",
        foreign_keys=[asignado_a],
        lazy="noload",
    )
    usuario_creador: Mapped["Usuario"] = relationship(
        "Usuario",
        foreign_keys=[asignado_por],
        lazy="noload",
    )
    comentarios: Mapped[list["ComentarioTarea"]] = relationship(
        "ComentarioTarea",
        back_populates="tarea",
        lazy="noload",
        cascade="all, delete-orphan",
    )


class ComentarioTarea(Base, UUIDPrimaryKeyMixin, TenantMixin):
    """Comentario append-only asociado a una Tarea.

    Sin soft delete (D6): si la tarea se elimina (soft), los comentarios
    quedan huérfanos pero no se exponen vía API (el join filtra tarea activa).
    Sin TimestampMixin: solo tiene creado_at (inmutable, no hay updated_at).
    """

    __tablename__ = "comentario_tarea"
    __table_args__ = (
        Index("ix_comentario_tarea_tarea_id", "tarea_id"),
        Index("ix_comentario_tarea_tenant", "tenant_id"),
        {"comment": "Comentarios append-only de tareas internas"},
    )

    tarea_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tarea.id"),
        nullable=False,
        comment="Tarea a la que pertenece el comentario",
    )
    autor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="Usuario que escribió el comentario (desde sesión)",
    )
    texto: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Contenido del comentario",
    )
    creado_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
        comment="Timestamp de creación (inmutable, servidor)",
    )

    # Relación inversa
    tarea: Mapped["Tarea"] = relationship(
        "Tarea",
        back_populates="comentarios",
        lazy="noload",
    )
