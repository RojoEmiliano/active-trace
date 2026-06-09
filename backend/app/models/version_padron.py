"""
app/models/version_padron.py — Modelo VersionPadron: versión del padrón por materia×cohorte (C-09).

Una VersionPadron representa una carga del padrón de alumnos para una tripleta
(tenant_id, materia_id, cohorte_id). Solo UNA versión puede estar activa=True
por tripleta; se garantiza mediante un índice parcial PostgreSQL único.

Tabla: version_padron
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import (
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class VersionPadron(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Versión del padrón de alumnos para una tripleta (tenant, materia, cohorte).

    Reglas de versionado:
      - Al activar una nueva versión, la anterior se desactiva (activa=False) en
        la misma transacción. El historial nunca se borra (soft delete solo en
        vaciado explícito).
      - El índice parcial uq_version_padron_activa garantiza a nivel DB que no
        existan dos versiones activas para la misma tripleta.
    """

    __tablename__ = "version_padron"
    __table_args__ = (
        # Partial unique index: solo una versión activa por (tenant, materia, cohorte)
        Index(
            "uq_version_padron_activa",
            "tenant_id", "materia_id", "cohorte_id",
            unique=True,
            postgresql_where="activa = TRUE",
        ),
        # Índice de búsqueda general
        Index("ix_version_padron_tenant_mat_coh", "tenant_id", "materia_id", "cohorte_id"),
        {"comment": "Versiones del padrón de alumnos por tenant/materia/cohorte"},
    )

    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        index=True,
        comment="FK a la Materia de este padrón",
    )
    cohorte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=False,
        index=True,
        comment="FK a la Cohorte de este padrón",
    )
    cargado_por: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK al Usuario que realizó la carga",
    )
    cargado_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timestamp de la carga",
    )
    activa: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="True = versión activa actual para esta tripleta (única por tripleta)",
    )

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("activa", False)
        super().__init__(**kwargs)
