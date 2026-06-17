"""
app/models/rol.py — Catálogo de roles per-tenant y tabla asociativa RolPermiso (C-04).

Rol: catálogo administrable por tenant. Los 7 roles del dominio son seed inicial.
RolPermiso: tabla m:n que vincula Rol (per-tenant) con Permiso (global).

Tablas: roles, rol_permiso
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Rol(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Rol administrable por tenant.

    Cada tenant empieza con los 7 roles del dominio (seed de migración 003).
    Un ADMIN puede crear roles adicionales, asignar/desasignar permisos y
    soft-delete roles custom. Los roles del dominio base no tienen protección
    especial en el modelo — la lógica de "no borrar roles base" va al Service.
    """

    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("tenant_id", "nombre", name="uq_roles_tenant_nombre"),
    )

    nombre: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        comment="Nombre del rol — único por tenant",
    )

    descripcion: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
        comment="Descripción del rol (opcional)",
    )


class RolPermiso(Base):
    """Asociación m:n entre Rol (per-tenant) y Permiso (global).

    La tabla tiene PK compuesta (rol_id, permiso_id). Usa soft-delete para
    mantener la propiedad audit append-only: revocar un permiso no elimina la
    fila sino que setea deleted_at.
    """

    __tablename__ = "rol_permiso"
    __table_args__ = (
        Index("ix_rol_permiso_rol_id", "rol_id"),
        Index("ix_rol_permiso_permiso_id", "permiso_id"),
    )

    rol_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
        comment="FK a roles.id",
    )

    permiso_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("permisos.id", ondelete="CASCADE"),
        primary_key=True,
        comment="FK a permisos.id",
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Soft delete timestamp — NULL = activo",
    )
