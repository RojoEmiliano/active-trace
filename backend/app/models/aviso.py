"""
app/models/aviso.py — Modelos ORM para el módulo de avisos institucionales (C-15).

Entidades:
  Aviso                  — aviso institucional con alcance configurable
  AcknowledgmentAviso    — confirmación de lectura por usuario (ack)

Tabla: aviso, acknowledgment_aviso
Multi-tenancy: tenant_id en todas las entidades.
Soft delete: deleted_at en Aviso (acks se conservan para auditoría).

Enums:
  AvisoAlcance    — Global | PorMateria | PorCohorte | PorRol
  AvisoSeveridad  — Info | Advertencia | Critico
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class AvisoAlcance(str, enum.Enum):
    """Alcance de destinatarios de un aviso institucional."""

    global_ = "Global"
    por_materia = "PorMateria"
    por_cohorte = "PorCohorte"
    por_rol = "PorRol"


class AvisoSeveridad(str, enum.Enum):
    """Nivel de severidad visual de un aviso."""

    info = "Info"
    advertencia = "Advertencia"
    critico = "Critico"


class Aviso(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Aviso institucional publicado por COORDINADOR o ADMIN.

    El campo `alcance` determina a qué usuarios se muestra el aviso:
      - Global: todos los usuarios autenticados del tenant.
      - PorRol: solo usuarios cuyo rol activo coincide con `rol_destino`.
      - PorMateria: usuarios con asignación activa en `materia_id`.
      - PorCohorte: usuarios que pertenecen a `cohorte_id`.

    El feed filtra por:
      - activo = true (soft delete respetado)
      - ahora >= inicio_en AND (fin_en IS NULL OR ahora <= fin_en)
      - alcance aplica al usuario actual
      - si requiere_ack = true y el usuario ya hizo ack → se excluye del feed

    Los avisos se ordenan por `orden ASC`.

    Restricciones:
      - titulo: NOT NULL, max 300 chars
      - cuerpo: NOT NULL, text libre
      - alcance: AvisoAlcance enum, NOT NULL
      - severidad: AvisoSeveridad enum, NOT NULL
      - inicio_en: NOT NULL (UTC)
      - fin_en: nullable (NULL = sin vencimiento)
      - materia_id: nullable (requerido cuando alcance=PorMateria)
      - cohorte_id: nullable (requerido cuando alcance=PorCohorte)
      - rol_destino: nullable (requerido cuando alcance=PorRol; NULL = todos)
      - requiere_ack: default False
      - orden: default 0
      - activo: default True
    """

    __tablename__ = "aviso"
    __table_args__ = (
        Index("ix_aviso_tenant_activo_vigencia", "tenant_id", "activo", "inicio_en", "fin_en"),
        {"comment": "Avisos institucionales multi-alcance con ventana de vigencia"},
    )

    titulo: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
        comment="Título del aviso",
    )
    cuerpo: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Cuerpo completo del aviso (texto libre)",
    )
    alcance: Mapped[AvisoAlcance] = mapped_column(
        Enum(
            AvisoAlcance,
            name="aviso_alcance",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        comment="Alcance de destinatarios: Global/PorMateria/PorCohorte/PorRol",
    )
    severidad: Mapped[AvisoSeveridad] = mapped_column(
        Enum(
            AvisoSeveridad,
            name="aviso_severidad",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=AvisoSeveridad.info,
        server_default="Info",
        comment="Nivel visual: Info/Advertencia/Critico",
    )
    materia_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("materia.id"),
        nullable=True,
        default=None,
        comment="FK a Materia — requerido cuando alcance=PorMateria",
    )
    cohorte_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=True,
        default=None,
        comment="FK a Cohorte — requerido cuando alcance=PorCohorte",
    )
    rol_destino: Mapped[str | None] = mapped_column(
        String(80),
        nullable=True,
        default=None,
        comment="Nombre del rol destinatario — requerido cuando alcance=PorRol; NULL=todos",
    )
    requiere_ack: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="True si el usuario debe confirmar lectura explícitamente",
    )
    orden: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="Orden de presentación ASC — controlado por el publicador",
    )
    inicio_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Inicio de la ventana de vigencia (UTC)",
    )
    fin_en: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Fin de la ventana de vigencia (UTC); NULL = sin vencimiento",
    )
    activo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
        comment="False tras soft delete; el feed lo excluye",
    )

    def __repr__(self) -> str:
        return (
            f"<Aviso id={self.id} titulo={self.titulo!r} "
            f"alcance={self.alcance} activo={self.activo}>"
        )


class AcknowledgmentAviso(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Confirmación de lectura de un aviso por un usuario.

    La operación es idempotente: un usuario solo puede tener un registro
    de ack por aviso (UNIQUE constraint en aviso_id, usuario_id).

    No hereda SoftDeleteMixin: los acks se conservan para auditoría incluso
    después del soft delete del aviso (D6 del design.md).

    Restricciones:
      - UNIQUE (aviso_id, usuario_id): un ack por par.
      - confirmado_at: timestamp UTC del momento de la confirmación.
    """

    __tablename__ = "acknowledgment_aviso"
    __table_args__ = (
        UniqueConstraint(
            "aviso_id", "usuario_id",
            name="uq_acknowledgment_aviso_aviso_usuario",
        ),
        Index("ix_acknowledgment_aviso_aviso_usuario", "aviso_id", "usuario_id"),
        {"comment": "Confirmaciones de lectura de avisos por usuario (acks)"},
    )

    aviso_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aviso.id"),
        nullable=False,
        comment="FK al aviso confirmado",
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK al usuario que confirmó",
    )
    confirmado_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timestamp UTC de la confirmación",
    )

    def __repr__(self) -> str:
        return (
            f"<AcknowledgmentAviso aviso_id={self.aviso_id} "
            f"usuario_id={self.usuario_id} at={self.confirmado_at}>"
        )
