"""
app/models/asignacion.py — Modelo Asignacion: usuario ↔ rol ↔ contexto académico (C-07).

Asignacion vincula a un Usuario con un Rol dentro de un contexto académico concreto
(materia, carrera, cohorte, comisiones). Es el eje del RBAC contextual y del equipo
docente. Reemplaza a UsuarioRol como fuente de autorización RBAC (con vigencia temporal).

Tabla: asignaciones
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import ARRAY, Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Asignacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Asignación usuario ↔ rol ↔ contexto académico con vigencia temporal.

    Campos de contexto (materia_id, carrera_id, cohorte_id, comisiones) son opcionales:
    - Un ADMIN de tenant tiene asignación sin contexto (rol global).
    - Un PROFESOR tiene asignación con materia_id y comisiones.

    estado_vigencia es una @property Python derivada de desde/hasta.
    No se almacena como columna — evita sincronización manual ante cambios de fecha.

    Restricciones:
      - desde: obligatorio.
      - usuario_id, rol_id: opcionales — NULL representa una materia planificada sin docente.
      - hasta = NULL: asignación abierta (sin fecha de vencimiento).
      - comisiones: ARRAY de strings PostgreSQL (puede ser lista vacía).
      - responsable_id: FK self-referencial a usuarios.id (jerarquía docente; nullable).
      - soft delete: deleted_at (nunca hard delete).
    """

    __tablename__ = "asignaciones"
    __table_args__ = (
        Index("ix_asignaciones_tenant_usuario", "tenant_id", "usuario_id"),
        Index("ix_asignaciones_tenant_rol", "tenant_id", "rol_id"),
        Index("ix_asignaciones_tenant_materia", "tenant_id", "materia_id"),
        {"comment": "Asignación usuario ↔ rol ↔ contexto académico con vigencia temporal"},
    )

    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=True,
        default=None,
        comment="FK → Usuario asignado (nullable: materia planificada sin docente)",
    )
    rol_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("roles.id"),
        nullable=True,
        default=None,
        comment="FK → Rol asignado (nullable cuando usuario_id es NULL)",
    )

    # Contexto académico — todos nullable (un ADMIN global no tiene contexto)
    materia_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("materia.id"),
        nullable=True,
        default=None,
        comment="FK → Materia del contexto (nullable)",
    )
    carrera_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("carrera.id"),
        nullable=True,
        default=None,
        comment="FK → Carrera del contexto (nullable)",
    )
    cohorte_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=True,
        default=None,
        comment="FK → Cohorte del contexto (nullable)",
    )
    comisiones: Mapped[list[str]] = mapped_column(
        ARRAY(String),
        nullable=False,
        default=list,
        server_default="{}",
        comment="Comisiones incluidas en esta asignación (lista de strings)",
    )

    # Jerarquía docente — FK self-referencial
    responsable_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=True,
        default=None,
        comment="FK → Usuario responsable (coordinador supervisor; nullable)",
    )

    # Vigencia temporal
    desde: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Inicio de vigencia de la asignación",
    )
    hasta: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="Fin de vigencia (NULL = abierta sin límite)",
    )

    # ------------------------------------------------------------------
    # Propiedad derivada — NO almacenada como columna
    # ------------------------------------------------------------------

    @property
    def estado_vigencia(self) -> str:
        """Devuelve 'vigente', 'vencida' o 'futura' según las fechas desde/hasta."""
        hoy = date.today()
        if self.desde > hoy:
            return "futura"
        if self.hasta is not None and self.hasta < hoy:
            return "vencida"
        return "vigente"

    def __repr__(self) -> str:
        return (
            f"<Asignacion id={self.id} usuario_id={self.usuario_id} "
            f"rol_id={self.rol_id} vigencia={self.estado_vigencia}>"
        )
