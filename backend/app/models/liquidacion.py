"""
app/models/liquidacion.py — Modelos ORM para el módulo de liquidaciones (C-18).

Entidades:
  SalarioBase   — monto base por rol con vigencia temporal (grilla salarial)
  SalarioPlus   — plus por grupo/rol con vigencia temporal
  Liquidacion   — resultado de liquidación calculado y denormalizado por docente/período

Tabla: salario_base, salario_plus, liquidacion
Multi-tenancy: tenant_id en todas las entidades.
Soft delete: deleted_at en todas.

Estados de Liquidacion:
  abierta  — calculada, aún modificable por recálculo
  cerrada  — inmutable (RN-22); no se puede recalcular
"""
from __future__ import annotations

import enum
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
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


class LiquidacionEstado(str, enum.Enum):
    """Estado de ciclo de vida de una Liquidacion."""

    abierta = "abierta"
    cerrada = "cerrada"


class SalarioBase(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Monto base para un rol dentro de una ventana de vigencia.

    Un solo registro activo por (tenant_id, rol) puede estar vigente para
    un período dado (no puede haber solapamiento). El servicio valida esta
    restricción antes de insertar.

    Restricciones:
      - rol: string del nombre del rol (PROFESOR, TUTOR, NEXO, COORDINADOR)
      - monto: Numeric(12,2), > 0
      - desde: fecha de inicio de vigencia (obligatorio)
      - hasta: fecha de fin de vigencia; NULL = abierta
    """

    __tablename__ = "salario_base"
    __table_args__ = (
        Index("ix_salario_base_tenant_rol_desde", "tenant_id", "rol", "desde"),
        {"comment": "Grilla salarial: monto base por rol con vigencia temporal"},
    )

    rol: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        comment="Nombre del rol: PROFESOR, TUTOR, NEXO, COORDINADOR",
    )
    monto: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Monto base en moneda del tenant (> 0)",
    )
    desde: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Inicio de la vigencia (inclusive)",
    )
    hasta: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="Fin de la vigencia (inclusive); NULL = abierta sin vencimiento",
    )

    def __repr__(self) -> str:
        return (
            f"<SalarioBase id={self.id} rol={self.rol!r} "
            f"monto={self.monto} desde={self.desde} hasta={self.hasta}>"
        )


class SalarioPlus(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Plus adicional por grupo de materias y rol con vigencia temporal.

    El plus se acumula N veces donde N = número de comisiones del docente
    en el grupo durante el período (RN-33/RN-34).

    Restricciones:
      - grupo: clave de texto libre configurada por el tenant (PA-22)
      - rol: nombre del rol
      - monto: Numeric(12,2), > 0
      - desde / hasta: ventana de vigencia
    """

    __tablename__ = "salario_plus"
    __table_args__ = (
        Index("ix_salario_plus_tenant_grupo_rol_desde", "tenant_id", "grupo", "rol", "desde"),
        {"comment": "Grilla salarial: plus por grupo/rol con vigencia temporal"},
    )

    grupo: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        comment="Clave del grupo de materias (texto libre, configurable por tenant)",
    )
    rol: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        comment="Nombre del rol al que aplica el plus",
    )
    descripcion: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
        default=None,
        comment="Descripción legible del plus (opcional)",
    )
    monto: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Monto del plus por comisión (> 0)",
    )
    desde: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Inicio de la vigencia (inclusive)",
    )
    hasta: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="Fin de la vigencia (inclusive); NULL = abierta sin vencimiento",
    )

    def __repr__(self) -> str:
        return (
            f"<SalarioPlus id={self.id} grupo={self.grupo!r} rol={self.rol!r} "
            f"monto={self.monto} desde={self.desde}>"
        )


class Liquidacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Resultado de liquidación calculado para un docente en un período.

    Los montos se almacenan denormalizados para garantizar inmutabilidad
    histórica aunque la grilla cambie en el futuro (D-01).

    periodo = texto AAAA-MM (D-02).
    Una vez cerrada (estado=cerrada) no puede ser recalculada (RN-22 / D-03).

    Restricciones:
      - usuario_id: FK a Usuario (docente liquidado)
      - cohorte_id: FK a Cohorte
      - periodo: texto AAAA-MM, NOT NULL
      - rol: nombre del rol del docente en el momento del cálculo
      - monto_base: Numeric(12,2)
      - monto_plus: Numeric(12,2)
      - total: Numeric(12,2) = monto_base + monto_plus
      - es_nexo: True si rol == "nexo" al calcular (RN-36, D-04)
      - excluido_por_factura: True si usuario.facturador=True (excluidos del cálculo)
      - estado: abierta | cerrada
      - UNIQUE (tenant_id, usuario_id, cohorte_id, periodo): un registro por docente/cohorte/mes
    """

    __tablename__ = "liquidacion"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "usuario_id", "cohorte_id", "periodo",
            name="uq_liquidacion_tenant_usuario_cohorte_periodo",
        ),
        Index("ix_liquidacion_tenant_cohorte_periodo", "tenant_id", "cohorte_id", "periodo"),
        Index("ix_liquidacion_tenant_usuario_periodo", "tenant_id", "usuario_id", "periodo"),
        {"comment": "Liquidación calculada por docente/cohorte/período (inmutable al cerrar)"},
    )

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK → Usuario (docente liquidado)",
    )
    cohorte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=False,
        comment="FK → Cohorte del período",
    )
    periodo: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        comment="Período en formato AAAA-MM (ej: 2025-07)",
    )
    rol: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        comment="Nombre del rol del docente al momento del cálculo",
    )
    monto_base: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Monto base aplicado (denormalizado para inmutabilidad histórica)",
    )
    monto_plus: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        server_default="0",
        comment="Suma de todos los plus aplicados en el período",
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="monto_base + monto_plus (denormalizado)",
    )
    es_nexo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="True si rol == nexo al calcular (RN-36); segmentado en KPIs",
    )
    excluido_por_factura: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="True si usuario.facturador=True; excluido del monto a pagar",
    )
    estado: Mapped[LiquidacionEstado] = mapped_column(
        Enum(
            LiquidacionEstado,
            name="liquidacion_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=LiquidacionEstado.abierta,
        server_default="abierta",
        comment="abierta = recalculable; cerrada = inmutable (RN-22)",
    )

    def __repr__(self) -> str:
        return (
            f"<Liquidacion id={self.id} usuario_id={self.usuario_id} "
            f"periodo={self.periodo!r} total={self.total} estado={self.estado}>"
        )
