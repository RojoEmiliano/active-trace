"""
app/models/umbral_materia.py — Modelo UmbralMateria: umbral de aprobación por asignación (C-10).

UmbralMateria permite a cada docente configurar el porcentaje mínimo aprobatorio
y los valores textuales aprobatorios para su asignación en una materia.
El scope es por asignacion_id: no afecta a otros docentes en la misma materia.

Tabla: umbral_materia
"""
from __future__ import annotations

import uuid

from sqlalchemy import ARRAY, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY as PG_ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

_DEFAULT_VALORES_APROBATORIOS = ["Satisfactorio", "Supera lo esperado"]


class UmbralMateria(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Umbral de aprobación por docente (asignacion_id) en una materia.

    Garantiza que el umbral de un docente no afecta a otros docentes de la misma
    materia mediante el scope de asignacion_id.
    """

    __tablename__ = "umbral_materia"
    __table_args__ = (
        UniqueConstraint("tenant_id", "asignacion_id", name="uq_umbral_tenant_asignacion"),
        {"comment": "Umbral de aprobación por docente y materia"},
    )

    asignacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asignaciones.id"),
        nullable=False,
        index=True,
        comment="FK a la Asignacion del docente — scope del umbral",
    )
    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="FK a la Materia — redundante con Asignacion, desnormalizado para queries",
    )
    umbral_pct: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=60,
        server_default="60",
        comment="Porcentaje mínimo aprobatorio (0-100, default 60)",
    )
    valores_aprobatorios: Mapped[list[str]] = mapped_column(
        PG_ARRAY(String),
        nullable=False,
        default=list,
        server_default='{"Satisfactorio","Supera lo esperado"}',
        comment="Valores textuales considerados aprobatorios",
    )

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("umbral_pct", 60)
        kwargs.setdefault("valores_aprobatorios", list(_DEFAULT_VALORES_APROBATORIOS))
        super().__init__(**kwargs)
