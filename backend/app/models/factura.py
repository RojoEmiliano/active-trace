"""
app/models/factura.py — Modelo ORM para comprobantes de docentes facturantes (C-18).

Entidades:
  Factura — comprobante de honorarios de un docente que factura (usuario.facturador=True)

Tabla: factura
Multi-tenancy: tenant_id.
Soft delete: deleted_at.

Estados:
  pendiente → abonada (una sola dirección, sin retroceso; RN-39)
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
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


class FacturaEstado(str, enum.Enum):
    """Estado del comprobante de factura."""

    pendiente = "pendiente"
    abonada = "abonada"


class Factura(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Comprobante de honorarios de un docente que factura.

    Solo puede existir para usuarios con facturador=True.
    No puede haber dos facturas activas del mismo (usuario_id, periodo).
    Estado solo avanza pendiente → abonada (RN-39).

    Restricciones:
      - usuario_id: FK a Usuario (debe tener facturador=True)
      - periodo: texto AAAA-MM
      - detalle: descripción libre del comprobante
      - referencia_archivo: ruta del PDF almacenado
      - tamano_kb: tamaño del archivo en KB
      - estado: pendiente | abonada
      - monto: monto facturado (Numeric 12,2)
      - abonada_at: timestamp UTC cuando se marcó abonada; NULL si pendiente
      - UNIQUE (tenant_id, usuario_id, periodo) sobre registros activos: validado en service
    """

    __tablename__ = "factura"
    __table_args__ = (
        Index("ix_factura_tenant_usuario_periodo", "tenant_id", "usuario_id", "periodo"),
        Index("ix_factura_tenant_estado", "tenant_id", "estado"),
        {"comment": "Comprobantes de honorarios de docentes facturantes"},
    )

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK → Usuario docente facturante",
    )
    periodo: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        comment="Período en formato AAAA-MM (ej: 2025-07)",
    )
    detalle: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Descripción libre del comprobante",
    )
    referencia_archivo: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
        comment="Ruta del PDF almacenado (relativa al bucket)",
    )
    tamano_kb: Mapped[float | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        default=None,
        comment="Tamaño del archivo en KB",
    )
    monto: Mapped[float | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
        default=None,
        comment="Monto facturado (puede cargarse posterior a la creación)",
    )
    estado: Mapped[FacturaEstado] = mapped_column(
        Enum(
            FacturaEstado,
            name="factura_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=FacturaEstado.pendiente,
        server_default="pendiente",
        comment="pendiente = no cobrada; abonada = pagada (transición one-way)",
    )
    abonada_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Timestamp UTC cuando se marcó como abonada; NULL si pendiente",
    )

    def __repr__(self) -> str:
        return (
            f"<Factura id={self.id} usuario_id={self.usuario_id} "
            f"periodo={self.periodo!r} estado={self.estado}>"
        )
