"""
app/models/usuario_rol.py — Asignación directa usuario <-> rol (C-04).

Tabla transitoria que permite asignar roles a usuarios sin vigencia temporal.
En C-07, cuando se implemente `Asignacion` con fechas desde/hasta, esta tabla
será migrada y `get_permisos_efectivos` usará Asignacion en su lugar.

Tabla: usuario_roles
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class UsuarioRol(Base):
    """Asignación m:n usuario <-> rol sin vigencia temporal.

    PK compuesta (usuario_id, rol_id). El scope de tenant se garantiza
    porque rol_id apunta a un Rol que ya tiene tenant_id.
    """

    __tablename__ = "usuario_roles"
    __table_args__ = (
        Index("ix_usuario_roles_usuario_id", "usuario_id"),
        Index("ix_usuario_roles_rol_id", "rol_id"),
    )

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        primary_key=True,
        comment="FK a usuarios.id",
    )

    rol_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
        comment="FK a roles.id",
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Soft delete timestamp — NULL = activo",
    )
