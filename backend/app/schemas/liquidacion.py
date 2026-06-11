"""
app/schemas/liquidacion.py — DTOs para el módulo de liquidaciones (C-18).

Schemas:
  SalarioBaseCreate         — crear entrada en la grilla salarial base
  SalarioBaseUpdate         — actualizar entrada (PATCH, campos opcionales)
  SalarioBaseOut            — respuesta de grilla base
  SalarioPlusCreate         — crear plus de grilla
  SalarioPlusUpdate         — actualizar plus (PATCH)
  SalarioPlusOut            — respuesta de plus
  CalcularPeriodoRequest    — payload para POST /liquidaciones/calcular
  CerrarPeriodoRequest      — payload para POST /liquidaciones/cerrar
  LiquidacionOut            — respuesta de una liquidación calculada
  HistorialPeriodoOut       — resumen de un período cerrado en el historial
  KpisLiquidacionOut        — KPIs de segmentación contable (RN-38)
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.liquidacion import LiquidacionEstado


class SalarioBaseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rol: str = Field(..., min_length=1, max_length=80)
    monto: Decimal = Field(..., gt=0, decimal_places=2)
    desde: date
    hasta: Optional[date] = None


class SalarioBaseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rol: Optional[str] = Field(None, min_length=1, max_length=80)
    monto: Optional[Decimal] = Field(None, gt=0, decimal_places=2)
    desde: Optional[date] = None
    hasta: Optional[date] = None


class SalarioBaseOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    rol: str
    monto: Decimal
    desde: date
    hasta: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class SalarioPlusCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grupo: str = Field(..., min_length=1, max_length=120)
    rol: str = Field(..., min_length=1, max_length=80)
    descripcion: Optional[str] = Field(None, max_length=300)
    monto: Decimal = Field(..., gt=0, decimal_places=2)
    desde: date
    hasta: Optional[date] = None


class SalarioPlusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grupo: Optional[str] = Field(None, min_length=1, max_length=120)
    rol: Optional[str] = Field(None, min_length=1, max_length=80)
    descripcion: Optional[str] = Field(None, max_length=300)
    monto: Optional[Decimal] = Field(None, gt=0, decimal_places=2)
    desde: Optional[date] = None
    hasta: Optional[date] = None


class SalarioPlusOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    grupo: str
    rol: str
    descripcion: Optional[str] = None
    monto: Decimal
    desde: date
    hasta: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class CalcularPeriodoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cohorte_id: uuid.UUID
    periodo: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="Formato AAAA-MM")


class CerrarPeriodoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cohorte_id: uuid.UUID
    periodo: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="Formato AAAA-MM")


class LiquidacionOut(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    usuario_id: uuid.UUID
    cohorte_id: uuid.UUID
    periodo: str
    rol: str
    monto_base: Decimal
    monto_plus: Decimal
    total: Decimal
    es_nexo: bool
    excluido_por_factura: bool
    estado: LiquidacionEstado
    created_at: datetime
    updated_at: datetime


class LiquidacionConNombres(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    tenant_id: uuid.UUID
    usuario_id: uuid.UUID
    usuario_nombre: str
    usuario_apellidos: str
    cohorte_id: uuid.UUID
    periodo: str
    rol: str
    monto_base: Decimal
    monto_plus: Decimal
    total: Decimal
    es_nexo: bool
    excluido_por_factura: bool
    estado: LiquidacionEstado
    created_at: datetime
    updated_at: datetime


class HistorialPeriodoOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    periodo: str
    cohorte_id: uuid.UUID
    estado: LiquidacionEstado
    total_consolidado: Decimal
    cerrada_at: Optional[datetime] = None


class KpisLiquidacionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_general: Decimal
    total_nexo: Decimal
    total_facturantes: Decimal
    docentes_liquidados: int
    docentes_facturantes: int
