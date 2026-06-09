"""
app/repositories/programa_materia_repository.py — Repositorio de ProgramaMateria (C-17).

Extiende BaseRepository con queries específicos del dominio:
  - get_activo: recupera el único programa activo para (materia, carrera, cohorte)
  - crear_con_upsert: soft delete del programa anterior + inserción del nuevo

Invariante: todos los queries filtran por tenant_id y deleted_at IS NULL
(heredado de BaseRepository o aplicado explícitamente en cada método).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.programa_materia import ProgramaMateria
from app.repositories.base import BaseRepository


class ProgramaMateriaRepository(BaseRepository[ProgramaMateria]):
    """Repositorio tenant-scoped para ProgramaMateria."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(ProgramaMateria, session, tenant_id)

    async def get_activo(
        self,
        materia_id: uuid.UUID,
        carrera_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> ProgramaMateria | None:
        """Retorna el programa activo para la combinación (materia, carrera, cohorte).

        Filtra por tenant_id (del contexto del repositorio) y deleted_at IS NULL.
        Retorna None si no existe programa activo para la combinación.

        Args:
            materia_id: UUID de la Materia.
            carrera_id: UUID de la Carrera.
            cohorte_id: UUID de la Cohorte.

        Returns:
            ProgramaMateria activo, o None si no existe.
        """
        stmt = select(ProgramaMateria).where(
            ProgramaMateria.tenant_id == self._tenant_id,
            ProgramaMateria.materia_id == materia_id,
            ProgramaMateria.carrera_id == carrera_id,
            ProgramaMateria.cohorte_id == cohorte_id,
            ProgramaMateria.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def crear_con_upsert(
        self,
        nuevo: ProgramaMateria,
    ) -> ProgramaMateria:
        """Crea un nuevo ProgramaMateria haciendo soft delete del anterior si existe.

        Implementa el upsert lógico de la decisión D2:
          1. Busca el programa activo para la misma combinación.
          2. Si existe, lo soft-delete.
          3. Inserta el nuevo registro.

        El caller es responsable de poblar los campos del objeto `nuevo`
        excepto tenant_id (que este método estampará vía BaseRepository.add).

        Args:
            nuevo: Instancia de ProgramaMateria sin tenant_id (se estampa aquí).

        Returns:
            El nuevo ProgramaMateria persistido.
        """
        anterior = await self.get_activo(
            nuevo.materia_id,
            nuevo.carrera_id,
            nuevo.cohorte_id,
        )
        if anterior is not None:
            anterior.deleted_at = datetime.now(timezone.utc)
            self._session.add(anterior)

        await self.add(nuevo)
        return nuevo
