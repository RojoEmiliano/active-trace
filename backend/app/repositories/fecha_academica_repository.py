"""
app/repositories/fecha_academica_repository.py — Repositorio de FechaAcademica (C-17).

Extiende BaseRepository con queries específicos del dominio:
  - listar: listado con filtros opcionales (materia, cohorte, tipo, periodo)
  - get_duplicado: detección del duplicado activo para la restricción de unicidad
  - actualizar: aplica cambios parciales

Invariante: todos los queries filtran por tenant_id y deleted_at IS NULL.
"""
from __future__ import annotations

import uuid

from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fecha_academica import FechaAcademica, TipoFechaAcademica
from app.repositories.base import BaseRepository


class FechaAcademicaRepository(BaseRepository[FechaAcademica]):
    """Repositorio tenant-scoped para FechaAcademica."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(FechaAcademica, session, tenant_id)

    async def get_duplicado(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        tipo: TipoFechaAcademica,
        numero: int,
        excluir_id: uuid.UUID | None = None,
    ) -> FechaAcademica | None:
        """Busca un registro activo con la misma combinación única.

        Usado para detectar conflicto 409 antes de insertar o actualizar.

        Args:
            materia_id: UUID de la Materia.
            cohorte_id: UUID de la Cohorte.
            tipo: Tipo de instancia evaluativa.
            numero: Número de instancia.
            excluir_id: Si se provee, excluye ese ID del resultado
                        (útil en updates — no choca consigo mismo).

        Returns:
            FechaAcademica activa con esa combinación, o None si no existe.
        """
        conditions = [
            FechaAcademica.tenant_id == self._tenant_id,
            FechaAcademica.materia_id == materia_id,
            FechaAcademica.cohorte_id == cohorte_id,
            FechaAcademica.tipo == tipo,
            FechaAcademica.numero == numero,
            FechaAcademica.deleted_at.is_(None),
        ]
        if excluir_id is not None:
            conditions.append(FechaAcademica.id != excluir_id)

        stmt = select(FechaAcademica).where(*conditions)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def listar(
        self,
        materia_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
        tipo: TipoFechaAcademica | None = None,
        periodo: str | None = None,
    ) -> list[FechaAcademica]:
        """Lista fechas académicas activas del tenant con filtros opcionales.

        Retorna resultados ordenados por fecha ascendente.

        Args:
            materia_id: Filtrar por materia (opcional).
            cohorte_id: Filtrar por cohorte (opcional).
            tipo: Filtrar por tipo de evaluación (opcional).
            periodo: Filtrar por período informativo (opcional).

        Returns:
            Lista de FechaAcademica activas que coinciden con los filtros,
            ordenadas por fecha ascendente.
        """
        conditions = [
            FechaAcademica.tenant_id == self._tenant_id,
            FechaAcademica.deleted_at.is_(None),
        ]
        if materia_id is not None:
            conditions.append(FechaAcademica.materia_id == materia_id)
        if cohorte_id is not None:
            conditions.append(FechaAcademica.cohorte_id == cohorte_id)
        if tipo is not None:
            conditions.append(FechaAcademica.tipo == tipo)
        if periodo is not None:
            conditions.append(FechaAcademica.periodo == periodo)

        stmt = (
            select(FechaAcademica)
            .where(*conditions)
            .order_by(asc(FechaAcademica.fecha))
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def actualizar(
        self, fecha: FechaAcademica, cambios: dict
    ) -> FechaAcademica:
        """Aplica un dict de cambios parciales a la FechaAcademica.

        Solo actualiza los campos provistos cuyo valor no sea None.

        Args:
            fecha: La FechaAcademica a modificar (ya cargada desde la sesión).
            cambios: Diccionario campo → valor. Los valores None se ignoran.

        Returns:
            La misma FechaAcademica con los cambios aplicados.
        """
        for campo, valor in cambios.items():
            if valor is not None:
                setattr(fecha, campo, valor)
        self._session.add(fecha)
        return fecha
