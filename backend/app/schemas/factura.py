"""
app/schemas/factura.py — DTOs para el módulo de facturas de docentes (C-18).

Schemas:
  FacturaCreate         — cargar nueva factura
  FacturaOut            — respuesta de una factura
  FacturaEstadoUpdate   — cambiar estado a abonada (PATCH /{id}/estado)
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.factura import FacturaEstado


class FacturaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    usuario_id: uuid.UUID
    periodo: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="Formato AAAA-MM")
    detalle: str = Field(..., min_length=1)
    referencia_archivo: Optional[str] = Field(None, max_length=500)
    tamano_kb: Optional[Decimal] = Field(None, gt=0)
    monto: Optional[Decimal] = Field(None, gt=0, decimal_places=2)


class FacturaOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    usuario_id: uuid.UUID
    periodo: str
    detalle: str
    referencia_archivo: Optional[str] = None
    tamano_kb: Optional[Decimal] = None
    monto: Optional[Decimal] = None
    estado: FacturaEstado
    abonada_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class FacturaConNombres(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    usuario_id: uuid.UUID
    usuario_nombre: str
    usuario_apellidos: str
    periodo: str
    detalle: str
    referencia_archivo: Optional[str] = None
    tamano_kb: Optional[Decimal] = None
    monto: Optional[Decimal] = None
    estado: FacturaEstado
    abonada_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class FacturaEstadoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: FacturaEstado = Field(..., description="Solo se acepta 'abonada'")
