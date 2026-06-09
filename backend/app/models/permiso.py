"""
app/models/permiso.py — Catálogo global de permisos atómicos (C-04).

Permiso es una entidad global del sistema (sin tenant_id): define el vocabulario
de capacidades atómicas expresadas como 'modulo:accion'. Los tenants no pueden
crear ni borrar permisos; solo pueden asignarlos a sus roles.

Tabla: permisos
"""
from __future__ import annotations

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Permiso(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Permiso atómico del sistema — vocabulario de capacidades.

    El nombre sigue el formato 'modulo:accion' (e.g., 'calificaciones:importar').
    Es global: no pertenece a ningún tenant. Los tenants asignan permisos a roles
    via RolPermiso.
    """

    __tablename__ = "permisos"
    __table_args__ = (
        UniqueConstraint("nombre", name="uq_permisos_nombre"),
    )

    nombre: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        comment="Capacidad atómica en formato 'modulo:accion'",
    )

    descripcion: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
        comment="Descripción legible del permiso (opcional)",
    )
