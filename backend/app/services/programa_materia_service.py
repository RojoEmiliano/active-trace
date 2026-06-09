"""
app/services/programa_materia_service.py — Servicio de negocio para ProgramaMateria (C-17).

Reglas de arquitectura:
  - No accede a la DB directamente — usa ProgramaMateriaRepository.
  - No hace session.commit() — el router controla la transacción.
  - Valida que materia_id, carrera_id y cohorte_id pertenezcan al tenant antes de crear.

D2: el upsert lógico (soft delete del anterior + nuevo registro) se delega al repositorio.
D5: Routers → Services → Repositories → Models — no hay acceso directo a DB en servicios.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.programa_materia import ProgramaMateria
from app.repositories.programa_materia_repository import ProgramaMateriaRepository
from app.repositories.carrera_repo import CarreraRepository
from app.repositories.cohorte_repo import CohorteRepository
from app.repositories.materia_repo import MateriaRepository
from app.schemas.programas import ProgramaMateriaCreate


class ProgramaMateriaService:
    """Lógica de negocio para el ciclo de vida de ProgramaMateria."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = ProgramaMateriaRepository(session, tenant_id)
        self._repo_materia = MateriaRepository(session, tenant_id)
        self._repo_carrera = CarreraRepository(session, tenant_id)
        self._repo_cohorte = CohorteRepository(session, tenant_id)

    async def crear(
        self,
        body: ProgramaMateriaCreate,
        actor_id: uuid.UUID,
    ) -> ProgramaMateria:
        """Crear o reemplazar el programa de materia para la combinación dada.

        Valida que materia, carrera y cohorte pertenezcan al tenant.
        Si ya existe un programa activo para la misma combinación, lo soft-deleta
        y crea uno nuevo (upsert lógico — D2).

        Args:
            body: DTO con los datos del nuevo programa.
            actor_id: UUID del usuario que realiza la carga (desde JWT).

        Returns:
            El nuevo ProgramaMateria creado.

        Raises:
            HTTPException(404): Si materia, carrera o cohorte no existen en el tenant.
        """
        await self._validar_entidades(body.materia_id, body.carrera_id, body.cohorte_id)

        nuevo = ProgramaMateria(
            materia_id=body.materia_id,
            carrera_id=body.carrera_id,
            cohorte_id=body.cohorte_id,
            titulo=body.titulo,
            referencia_archivo=body.referencia_archivo,
            cargado_por=actor_id,
            cargado_at=datetime.now(timezone.utc),
        )
        await self._repo.crear_con_upsert(nuevo)
        await self._session.flush()
        return nuevo

    async def obtener_activo(
        self,
        materia_id: uuid.UUID,
        carrera_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> ProgramaMateria:
        """Obtener el programa activo para una combinación materia × carrera × cohorte.

        Args:
            materia_id: UUID de la Materia.
            carrera_id: UUID de la Carrera.
            cohorte_id: UUID de la Cohorte.

        Returns:
            El ProgramaMateria activo.

        Raises:
            HTTPException(404): Si no existe programa activo para la combinación.
        """
        programa = await self._repo.get_activo(materia_id, carrera_id, cohorte_id)
        if programa is None:
            raise HTTPException(
                status_code=404,
                detail="No existe un programa activo para la combinación solicitada",
            )
        return programa

    async def eliminar(self, programa_id: uuid.UUID) -> None:
        """Soft delete de un programa por ID.

        Args:
            programa_id: UUID del ProgramaMateria a eliminar.

        Raises:
            HTTPException(404): Si el programa no existe o ya fue eliminado.
        """
        eliminado = await self._repo.soft_delete(programa_id)
        if not eliminado:
            raise HTTPException(
                status_code=404,
                detail="Programa no encontrado o ya eliminado",
            )
        await self._session.flush()

    # ------------------------------------------------------------------
    # Helpers privados
    # ------------------------------------------------------------------

    async def _validar_entidades(
        self,
        materia_id: uuid.UUID,
        carrera_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> None:
        """Verifica que materia, carrera y cohorte existan en el tenant.

        Raises:
            HTTPException(404): Si alguna de las entidades no existe en el tenant.
        """
        if await self._repo_materia.get_by_id(materia_id) is None:
            raise HTTPException(status_code=404, detail=f"Materia {materia_id} no encontrada en el tenant")
        if await self._repo_carrera.get_by_id(carrera_id) is None:
            raise HTTPException(status_code=404, detail=f"Carrera {carrera_id} no encontrada en el tenant")
        if await self._repo_cohorte.get_by_id(cohorte_id) is None:
            raise HTTPException(status_code=404, detail=f"Cohorte {cohorte_id} no encontrada en el tenant")
