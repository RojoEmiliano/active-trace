"""
app/schemas/aviso.py — DTOs para el módulo de avisos institucionales (C-15).

Todos los schemas usan `model_config = ConfigDict(extra='forbid')` para rechazar
campos no declarados (regla dura #5 del proyecto).

Schemas:
  AvisoCreateSchema       — creación de un aviso institucional
  AvisoUpdateSchema       — modificación de un aviso existente (todos los campos)
  AvisoResponseSchema     — respuesta con todos los campos del modelo + id/tenant_id
  AckResponseSchema       — respuesta de confirmación de lectura
  AvisoContadoresSchema   — contadores derivados (total_confirmados, total_destinatarios_estimados)
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.aviso import AvisoAlcance, AvisoSeveridad


class AvisoCreateSchema(BaseModel):
    """Payload para crear un aviso institucional.

    Validaciones cruzadas:
      - alcance=PorMateria requiere materia_id
      - alcance=PorCohorte requiere cohorte_id
      - alcance=PorRol requiere rol_destino
    """

    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(..., min_length=1, max_length=300)
    cuerpo: str = Field(..., min_length=1)
    alcance: AvisoAlcance
    severidad: AvisoSeveridad = AvisoSeveridad.info
    materia_id: Optional[uuid.UUID] = None
    cohorte_id: Optional[uuid.UUID] = None
    rol_destino: Optional[str] = Field(None, max_length=80)
    requiere_ack: bool = False
    orden: int = Field(default=0, ge=0)
    inicio_en: datetime
    fin_en: Optional[datetime] = None

    @model_validator(mode="after")
    def validar_campos_por_alcance(self) -> "AvisoCreateSchema":
        """Valida que los campos obligatorios según el alcance estén presentes."""
        if self.alcance == AvisoAlcance.por_materia and self.materia_id is None:
            raise ValueError("materia_id es requerido cuando alcance=PorMateria")
        if self.alcance == AvisoAlcance.por_cohorte and self.cohorte_id is None:
            raise ValueError("cohorte_id es requerido cuando alcance=PorCohorte")
        if self.alcance == AvisoAlcance.por_rol and self.rol_destino is None:
            raise ValueError("rol_destino es requerido cuando alcance=PorRol")
        return self


class AvisoUpdateSchema(BaseModel):
    """Payload para editar un aviso existente.

    Todos los campos son opcionales — permite actualizaciones parciales.
    Las mismas validaciones cruzadas aplican si se proveen alcance/campos relacionados.
    """

    model_config = ConfigDict(extra="forbid")

    titulo: Optional[str] = Field(None, min_length=1, max_length=300)
    cuerpo: Optional[str] = Field(None, min_length=1)
    alcance: Optional[AvisoAlcance] = None
    severidad: Optional[AvisoSeveridad] = None
    materia_id: Optional[uuid.UUID] = None
    cohorte_id: Optional[uuid.UUID] = None
    rol_destino: Optional[str] = Field(None, max_length=80)
    requiere_ack: Optional[bool] = None
    orden: Optional[int] = Field(None, ge=0)
    inicio_en: Optional[datetime] = None
    fin_en: Optional[datetime] = None

    @model_validator(mode="after")
    def validar_campos_por_alcance(self) -> "AvisoUpdateSchema":
        """Valida campos obligatorios por alcance solo cuando alcance está presente."""
        if self.alcance is None:
            return self
        if self.alcance == AvisoAlcance.por_materia and self.materia_id is None:
            raise ValueError("materia_id es requerido cuando alcance=PorMateria")
        if self.alcance == AvisoAlcance.por_cohorte and self.cohorte_id is None:
            raise ValueError("cohorte_id es requerido cuando alcance=PorCohorte")
        if self.alcance == AvisoAlcance.por_rol and self.rol_destino is None:
            raise ValueError("rol_destino es requerido cuando alcance=PorRol")
        return self


class AvisoResponseSchema(BaseModel):
    """Respuesta con todos los campos de un aviso."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    titulo: str
    cuerpo: str
    alcance: AvisoAlcance
    severidad: AvisoSeveridad
    materia_id: Optional[uuid.UUID] = None
    cohorte_id: Optional[uuid.UUID] = None
    rol_destino: Optional[str] = None
    requiere_ack: bool
    orden: int
    inicio_en: datetime
    fin_en: Optional[datetime] = None
    activo: bool
    created_at: datetime
    updated_at: datetime


class AckResponseSchema(BaseModel):
    """Respuesta tras confirmar lectura de un aviso."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    aviso_id: uuid.UUID
    usuario_id: uuid.UUID
    confirmado_at: datetime


class AvisoContadoresSchema(BaseModel):
    """Contadores derivados de AcknowledgmentAviso — NO denormalizados."""

    model_config = ConfigDict(extra="forbid")

    total_confirmados: int
    total_destinatarios_estimados: int
