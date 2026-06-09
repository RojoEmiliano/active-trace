"""app/schemas/analisis.py — Schemas Pydantic de análisis de atrasados (C-11).

DTOs de respuesta para los endpoints de /api/v1/analisis/*.
Todos usan extra='forbid' para rechazar campos no declarados.
"""
from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field


class AlumnoAtrasadoSchema(BaseModel):
    """Alumno identificado como atrasado según RN-06."""

    model_config = ConfigDict(extra="forbid")

    entrada_padron_id: uuid.UUID
    nombre: str
    apellidos: str
    motivo: str  # "actividad_faltante" | "nota_insuficiente"
    actividades_faltantes: list[str] = Field(default_factory=list)
    actividades_insuficientes: list[str] = Field(default_factory=list)


class RankingItemSchema(BaseModel):
    """Elemento del ranking de actividades aprobadas (RN-09)."""

    model_config = ConfigDict(extra="forbid")

    entrada_padron_id: uuid.UUID
    nombre: str
    apellidos: str
    aprobadas: int
    posicion: int


class ReporteRapidoSchema(BaseModel):
    """Métricas consolidadas de una materia/cohorte."""

    model_config = ConfigDict(extra="forbid")

    total_alumnos: int
    total_atrasados: int
    total_aprobados: int
    tasa_aprobacion: float  # porcentaje 0.0–100.0
    sin_datos: bool = False


class NotaFinalSchema(BaseModel):
    """Nota final agrupada por alumno."""

    model_config = ConfigDict(extra="forbid")

    entrada_padron_id: uuid.UUID
    nombre: str
    apellidos: str
    actividades: list[str]
    nota_promedio: float | None
    aprobado_final: bool


class TpSinCorregirSchema(BaseModel):
    """Entrega textual finalizada en LMS pero sin calificación registrada (RN-07, RN-08)."""

    model_config = ConfigDict(extra="forbid")

    entrada_padron_id: uuid.UUID | None
    alumno_email: str
    actividad: str
    fecha_finalizacion_lms: str | None = None
