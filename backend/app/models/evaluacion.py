"""
app/models/evaluacion.py — Modelos ORM para el módulo de coloquios (C-14).

Entidades:
  Evaluacion         — convocatoria de evaluación oral (coloquio)
  EvaluacionAlumno   — tabla asociativa: alumnos habilitados a una convocatoria
  ReservaEvaluacion  — reserva de turno por un alumno habilitado
  ResultadoEvaluacion — resultado final registrado por el coordinador/admin

Tabla: evaluacion, evaluacion_alumno, reserva_evaluacion, resultado_evaluacion
Multi-tenancy: tenant_id en todas las entidades.
Soft delete: deleted_at en Evaluacion, ReservaEvaluacion, ResultadoEvaluacion.

Enums:
  EvaluacionTipo  — Parcial | TP | Coloquio | Recuperatorio
  ReservaEstado   — Activa | Cancelada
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
    Integer,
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


class EvaluacionTipo(str, enum.Enum):
    """Tipo de evaluación académica."""

    parcial = "Parcial"
    tp = "TP"
    coloquio = "Coloquio"
    recuperatorio = "Recuperatorio"


class ReservaEstado(str, enum.Enum):
    """Estado de una reserva de turno."""

    activa = "Activa"
    cancelada = "Cancelada"


class Evaluacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Convocatoria de evaluación oral (coloquio).

    Una convocatoria define la materia, cohorte, tipo, instancia y las
    condiciones de cupo (días disponibles × cupos por día).

    El control de cupos es lógico: no hay filas físicas de turnos.
    Los cupos libres = dias_disponibles * cupos_por_dia - COUNT(reservas activas).

    Restricciones:
      - materia_id FK → materia.id (NOT NULL)
      - cohorte_id FK → cohorte.id (NOT NULL)
      - tipo: EvaluacionTipo enum
      - instancia: denominación libre (ej. "Coloquio Final")
      - dias_disponibles: ventana de inscripción en días desde fecha_inicio
      - fecha_inicio: fecha de apertura de la inscripción
      - cupos_por_dia: máximo de reservas por día
    """

    __tablename__ = "evaluacion"
    __table_args__ = (
        Index("ix_evaluacion_tenant_materia", "tenant_id", "materia_id"),
        Index("ix_evaluacion_tenant_cohorte", "tenant_id", "cohorte_id"),
        {"comment": "Convocatorias de evaluación oral (coloquios) por tenant"},
    )

    materia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("materia.id"),
        nullable=False,
        comment="FK a la Materia de la convocatoria",
    )
    cohorte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorte.id"),
        nullable=False,
        comment="FK a la Cohorte convocada",
    )
    tipo: Mapped[EvaluacionTipo] = mapped_column(
        Enum(
            EvaluacionTipo,
            name="evaluacion_tipo",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=EvaluacionTipo.coloquio,
        server_default="Coloquio",
        comment="Tipo de evaluación: Parcial, TP, Coloquio, Recuperatorio",
    )
    instancia: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Denominación libre de la instancia (ej. 'Coloquio Final')",
    )
    dias_disponibles: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Ventana de inscripción en días desde fecha_inicio",
    )
    fecha_inicio: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha de apertura de la inscripción",
    )
    cupos_por_dia: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Máximo de reservas activas por día",
    )

    def __repr__(self) -> str:
        return (
            f"<Evaluacion id={self.id} instancia={self.instancia!r} "
            f"tipo={self.tipo} materia_id={self.materia_id}>"
        )


class EvaluacionAlumno(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Tabla asociativa: alumnos habilitados a una convocatoria (D4).

    Un alumno debe estar en esta tabla para poder reservar un turno.
    La relación es many-to-many: un alumno puede estar en múltiples
    convocatorias y una convocatoria tiene múltiples alumnos habilitados.

    Hereda TenantMixin para poder filtrar por tenant sin join a evaluacion.
    No hereda SoftDeleteMixin: la operación de importar es un upsert idempotente.

    Restricciones:
      - UNIQUE (evaluacion_id, alumno_id): cada alumno está habilitado una vez
        por convocatoria.
    """

    __tablename__ = "evaluacion_alumno"
    __table_args__ = (
        UniqueConstraint(
            "evaluacion_id", "alumno_id",
            name="uq_evaluacion_alumno_evaluacion_alumno",
        ),
        Index("ix_evaluacion_alumno_evaluacion", "evaluacion_id"),
        Index("ix_evaluacion_alumno_alumno", "alumno_id"),
        {"comment": "Alumnos habilitados a una convocatoria de evaluación"},
    )

    evaluacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evaluacion.id"),
        nullable=False,
        comment="FK a la convocatoria",
    )
    alumno_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK al usuario alumno habilitado",
    )

    def __repr__(self) -> str:
        return (
            f"<EvaluacionAlumno evaluacion_id={self.evaluacion_id} "
            f"alumno_id={self.alumno_id}>"
        )


class ReservaEvaluacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Reserva de turno de un alumno habilitado para una convocatoria.

    El alumno elige una fecha dentro de la ventana de inscripción.
    El estado inicial es Activa; puede pasar a Cancelada (no hay hard delete).

    Restricciones:
      - UNIQUE (alumno_id, evaluacion_id) WHERE estado = 'Activa':
        un alumno no puede tener dos reservas activas para la misma convocatoria.
        Se implementa a nivel de aplicación (verificación antes de insertar).
      - fecha_hora: NOT NULL — el alumno debe elegir una fecha.
    """

    __tablename__ = "reserva_evaluacion"
    __table_args__ = (
        Index("ix_reserva_evaluacion_evaluacion", "evaluacion_id"),
        Index("ix_reserva_evaluacion_alumno", "alumno_id"),
        Index("ix_reserva_evaluacion_tenant_estado", "tenant_id", "estado"),
        {"comment": "Reservas de turno de alumnos para convocatorias de evaluación"},
    )

    evaluacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evaluacion.id"),
        nullable=False,
        comment="FK a la convocatoria",
    )
    alumno_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK al usuario alumno que reserva",
    )
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha elegida por el alumno (NOT NULL — OQ-1 resuelto: requerida)",
    )
    estado: Mapped[ReservaEstado] = mapped_column(
        Enum(
            ReservaEstado,
            name="reserva_estado",
            create_constraint=True,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=ReservaEstado.activa,
        server_default="Activa",
        comment="Estado de la reserva: Activa o Cancelada",
    )

    def __repr__(self) -> str:
        return (
            f"<ReservaEvaluacion id={self.id} alumno_id={self.alumno_id} "
            f"evaluacion_id={self.evaluacion_id} estado={self.estado}>"
        )


class ResultadoEvaluacion(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """Resultado final registrado por COORDINADOR/ADMIN para un alumno en una convocatoria.

    Restricciones:
      - UNIQUE (alumno_id, evaluacion_id): un solo resultado por par.
        Se implementa a nivel de aplicación (verificación antes de insertar).
      - nota_final: string — puede ser numérica ("8") o cualitativa ("Aprobado").
    """

    __tablename__ = "resultado_evaluacion"
    __table_args__ = (
        UniqueConstraint(
            "alumno_id", "evaluacion_id",
            name="uq_resultado_alumno_evaluacion",
        ),
        Index("ix_resultado_evaluacion_evaluacion", "evaluacion_id"),
        Index("ix_resultado_evaluacion_alumno", "alumno_id"),
        {"comment": "Resultados finales de evaluaciones por alumno y convocatoria"},
    )

    evaluacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evaluacion.id"),
        nullable=False,
        comment="FK a la convocatoria",
    )
    alumno_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id"),
        nullable=False,
        comment="FK al usuario alumno evaluado",
    )
    nota_final: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Nota final — numérica o cualitativa (ej. '8' o 'Aprobado')",
    )

    def __repr__(self) -> str:
        return (
            f"<ResultadoEvaluacion id={self.id} alumno_id={self.alumno_id} "
            f"evaluacion_id={self.evaluacion_id} nota_final={self.nota_final!r}>"
        )
