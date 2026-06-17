"""
app/models/encuentros.py — Modelos SlotEncuentro e InstanciaEncuentro (C-13).

SlotEncuentro: plantilla de un encuentro (recurrente o único).
InstanciaEncuentro: ocurrencia concreta de un encuentro.

Tablas: slot_encuentro, instancia_encuentro
"""
from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class TipoEncuentro(str, enum.Enum):
    sincronicoStr = "Sincrónico"
    asincronicoStr = "Asincrónico"

    # aliases for usage without accents
    sincronico = "Sincrónico"
    asincronico = "Asincrónico"


class ModalidadEncuentro(str, enum.Enum):
    virtual = "Virtual"
    presencial = "Presencial"


class EstadoInstancia(str, enum.Enum):
    programado = "Programado"
    realizado = "Realizado"
    cancelado = "Cancelado"


class SlotEncuentro(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Plantilla de encuentro (recurrente o único).

    - cant_semanas=0 + fecha_unica: encuentro único (1 instancia)
    - cant_semanas>0 + fecha_inicio: encuentro recurrente (N instancias semanales)
    """

    __tablename__ = "slot_encuentro"
    __table_args__ = (
        Index("ix_slot_encuentro_tenant_asignacion", "tenant_id", "asignacion_id"),
        {"comment": "Plantilla de encuentro recurrente o único"},
    )

    asignacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asignaciones.id"),
        nullable=False,
        comment="FK → Asignacion del docente responsable",
    )
    tipo: Mapped[TipoEncuentro] = mapped_column(
        Enum(TipoEncuentro, name="tipo_encuentro", create_type=False),
        nullable=False,
        comment="Sincrónico o Asincrónico",
    )
    modalidad: Mapped[ModalidadEncuentro] = mapped_column(
        Enum(ModalidadEncuentro, name="modalidad_encuentro", create_type=False),
        nullable=False,
        comment="Virtual o Presencial",
    )
    cant_semanas: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Número de semanas de recurrencia. 0 = encuentro único.",
    )
    fecha_inicio: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="Fecha de inicio de recurrencia (requerida si cant_semanas > 0)",
    )
    fecha_unica: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="Fecha del encuentro único (requerida si cant_semanas = 0)",
    )
    duracion_minutos: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Duración del encuentro en minutos",
    )
    titulo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Título o nombre del encuentro",
    )
    meet_url: Mapped[str | None] = mapped_column(
        String(2000),
        nullable=True,
        default=None,
        comment="URL del encuentro virtual (opcional)",
    )

    def __repr__(self) -> str:
        return (
            f"<SlotEncuentro id={self.id} tipo={self.tipo} "
            f"cant_semanas={self.cant_semanas}>"
        )


class InstanciaEncuentro(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Ocurrencia concreta de un encuentro.

    Derivada de un SlotEncuentro. Los campos estado, meet_url, video_url
    y comentario son editables post-creación.
    """

    __tablename__ = "instancia_encuentro"
    __table_args__ = (
        Index("ix_instancia_encuentro_tenant_slot", "tenant_id", "slot_id"),
        Index("ix_instancia_encuentro_tenant_fecha", "tenant_id", "fecha_hora"),
        {"comment": "Ocurrencia concreta de un encuentro derivada de un slot"},
    )

    slot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("slot_encuentro.id"),
        nullable=False,
        comment="FK → SlotEncuentro plantilla",
    )
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha y hora del encuentro",
    )
    estado: Mapped[EstadoInstancia] = mapped_column(
        Enum(EstadoInstancia, name="estado_instancia", create_type=False),
        nullable=False,
        default=EstadoInstancia.programado,
        comment="Estado del encuentro: Programado, Realizado o Cancelado",
    )
    meet_url: Mapped[str | None] = mapped_column(
        String(2000),
        nullable=True,
        default=None,
        comment="URL override (sobreescribe el del slot para esta instancia)",
    )
    video_url: Mapped[str | None] = mapped_column(
        String(2000),
        nullable=True,
        default=None,
        comment="URL de la grabación (solo válido cuando estado=Realizado)",
    )
    comentario: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        default=None,
        comment="Comentario adicional del docente sobre esta instancia",
    )

    def __repr__(self) -> str:
        return (
            f"<InstanciaEncuentro id={self.id} slot_id={self.slot_id} "
            f"fecha_hora={self.fecha_hora} estado={self.estado}>"
        )
