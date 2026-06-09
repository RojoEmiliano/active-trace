"""
app/services/carrera_service.py — Servicio de negocio para Carrera (C-06).

Reglas de arquitectura:
  - No accede a la DB directamente — usa CarreraRepository.
  - No hace session.commit() — el router controla la transacción.
  - Verifica unicidad antes de insertar para dar HTTP 409 con mensaje descriptivo.
  - Llama a audit() con los códigos CARRERA_CREAR / CARRERA_MODIFICAR.

Reglas de dominio:
  - El par (tenant_id, codigo) debe ser único en el tenant.
  - Una carrera inactiva sigue siendo referenciable; solo bloquea nuevas cohortes.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models.carrera import Carrera, CarreraEstado
from app.repositories.carrera_repo import CarreraRepository
from app.schemas.carrera import CarreraCreate, CarreraUpdate


class CarreraService:
    """Lógica de negocio para el ciclo de vida de Carrera."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = CarreraRepository(session, tenant_id)

    async def crear(
        self,
        body: CarreraCreate,
        actor_id: uuid.UUID,
    ) -> Carrera:
        """Crear una nueva Carrera en el tenant.

        Verifica que el código no exista en el tenant antes de insertar.
        Registra CARRERA_CREAR en el audit log.

        Args:
            body: DTO con codigo y nombre.
            actor_id: UUID del usuario que realiza la acción (desde JWT).

        Returns:
            La Carrera creada (no commiteada — el router hace commit).

        Raises:
            HTTPException(409): Si ya existe una Carrera con el mismo código
                                en este tenant.
        """
        existente = await self._repo.get_by_codigo(body.codigo)
        if existente is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Ya existe una carrera con código '{body.codigo}' en este tenant",
            )

        carrera = Carrera(codigo=body.codigo, nombre=body.nombre)
        await self._repo.add(carrera)
        await self._session.flush()  # genera el id antes de auditar

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="CARRERA_CREAR",
            detalle={"codigo": body.codigo, "nombre": body.nombre},
        )

        return carrera

    async def obtener(self, carrera_id: uuid.UUID) -> Carrera:
        """Obtener una Carrera por ID.

        Args:
            carrera_id: UUID de la carrera a buscar.

        Returns:
            La Carrera encontrada.

        Raises:
            HTTPException(404): Si no existe o no pertenece al tenant.
        """
        carrera = await self._repo.get_by_id(carrera_id)
        if carrera is None:
            raise HTTPException(status_code=404, detail="Carrera no encontrada")
        return carrera

    async def listar(
        self, estado: CarreraEstado | None = None
    ) -> list[Carrera]:
        """Listar carreras del tenant, opcionalmente filtradas por estado.

        Args:
            estado: Filtro opcional de estado (Activa/Inactiva).

        Returns:
            Lista de Carrera del tenant.
        """
        return await self._repo.list_by_estado(estado)

    async def actualizar(
        self,
        carrera_id: uuid.UUID,
        body: CarreraUpdate,
        actor_id: uuid.UUID,
    ) -> Carrera:
        """Actualizar parcialmente una Carrera.

        Si se cambia el código, verifica que el nuevo código no exista en el tenant.
        Registra CARRERA_MODIFICAR en el audit log.

        Args:
            carrera_id: UUID de la carrera a modificar.
            body: DTO con los campos a actualizar (solo los no-None se aplican).
            actor_id: UUID del usuario que realiza la acción.

        Returns:
            La Carrera actualizada.

        Raises:
            HTTPException(404): Si la carrera no existe.
            HTTPException(409): Si el nuevo código ya está en uso en el tenant.
        """
        carrera = await self.obtener(carrera_id)

        # Verificar unicidad del nuevo código si se está cambiando
        if body.codigo is not None and body.codigo != carrera.codigo:
            existente = await self._repo.get_by_codigo(body.codigo)
            if existente is not None:
                raise HTTPException(
                    status_code=409,
                    detail=f"Ya existe una carrera con código '{body.codigo}' en este tenant",
                )

        cambios = body.model_dump(exclude_none=True)
        await self._repo.update(carrera, cambios)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="CARRERA_MODIFICAR",
            detalle={"carrera_id": str(carrera_id), **cambios},
        )

        return carrera
