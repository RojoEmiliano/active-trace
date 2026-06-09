"""
app/schemas/coloquio.py — DTOs para el módulo de coloquios/evaluaciones (C-14).

Todos los schemas usan `model_config = ConfigDict(extra='forbid')` para rechazar
campos no declarados (regla dura #5 del proyecto).

Schemas:
  ConvocatoriaCreate      — creación de una nueva convocatoria
  ConvocatoriaUpdate      — modificación parcial de una convocatoria
  ConvocatoriaOut         — respuesta con métricas operativas calculadas
  AlumnosImportPayload    — lista de alumno_ids para habilitar
  AlumnosImportResult     — resultado del upsert masivo
  ReservaCreate           — cuerpo de la reserva (fecha_hora del turno)
  ReservaOut              — reserva con datos de la convocatoria
  ResultadoCreate         — registro de nota final
  ResultadoUpdate         — modificación de nota final
  ResultadoOut            — resultado con datos del alumno
  MetricasColoquiosOut    — panel de métricas globales
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.evaluacion import EvaluacionTipo, ReservaEstado


class ConvocatoriaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    materia_id: uuid.UUID
    cohorte_id: uuid.UUID
    instancia: str = Field(..., min_length=1, max_length=200)
    tipo: EvaluacionTipo = EvaluacionTipo.coloquio
    dias_disponibles: int = Field(..., ge=1, description="Días con turnos disponibles (>= 1)")
    fecha_inicio: datetime
    cupos_por_dia: int = Field(..., ge=1, description="Cupos por día (>= 1)")


class ConvocatoriaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instancia: Optional[str] = Field(None, min_length=1, max_length=200)
    dias_disponibles: Optional[int] = Field(None, ge=1)
    cupos_por_dia: Optional[int] = Field(None, ge=1)
    fecha_inicio: Optional[datetime] = None


class ConvocatoriaOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    materia_id: uuid.UUID
    cohorte_id: uuid.UUID
    tipo: EvaluacionTipo
    instancia: str
    dias_disponibles: int
    fecha_inicio: datetime
    cupos_por_dia: int
    created_at: datetime
    # Métricas calculadas on-the-fly (no persisten en DB)
    cupos_libres: int = 0
    convocados: int = 0
    reservas_activas: int = 0


class AlumnosImportPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno_ids: list[uuid.UUID] = Field(default_factory=list)


class AlumnosImportResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_vinculados: int
    total_enviados: int


class ReservaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fecha_hora: datetime = Field(..., description="Fecha y hora del turno elegido por el alumno")


class ReservaOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    evaluacion_id: uuid.UUID
    alumno_id: uuid.UUID
    fecha_hora: datetime
    estado: ReservaEstado
    created_at: datetime


class ResultadoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alumno_id: uuid.UUID
    nota_final: str = Field(..., min_length=1, max_length=100)


class ResultadoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nota_final: str = Field(..., min_length=1, max_length=100)


class ResultadoOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    evaluacion_id: uuid.UUID
    alumno_id: uuid.UUID
    nota_final: str
    created_at: datetime
    # Datos del alumno (enriquecidos en capa de servicio)
    nombre_alumno: Optional[str] = None
    apellidos_alumno: Optional[str] = None


class MetricasColoquiosOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_alumnos_convocados: int
    convocatorias_activas: int
    reservas_activas: int
    notas_registradas: int
