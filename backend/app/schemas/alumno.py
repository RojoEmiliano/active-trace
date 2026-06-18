"""app/schemas/alumno.py — Schemas de respuesta para el panel del alumno."""
from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CalificacionAlumnoItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actividad: str
    nota_numerica: float | None
    nota_textual: str | None
    aprobado: bool


class MateriaAlumnoItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    materia_nombre: str
    materia_codigo: str
    cohorte_id: uuid.UUID
    cohorte_nombre: str
    cohorte_anio: int
    calificaciones: list[CalificacionAlumnoItem]
    total: int
    aprobadas: int
    umbral_pct: int | None = None
    estado_atraso: Literal["al_dia", "atrasado", "sin_datos"] = "sin_datos"


class SituacionAlumnoSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str | None
    apellidos: str | None
    materias: list[MateriaAlumnoItem]
