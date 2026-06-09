"""
app/services/cohorte_service.py — Servicio de negocio para Cohorte (C-06).

Reglas de arquitectura:
  - No accede a la DB directamente — usa CohorteRepository y CarreraRepository.
  - No hace session.commit() — el router controla la transacción.
  - Valida carrera activa antes de crear una nueva cohorte.
  - Llama a audit() con COHORTE_CREAR / COHORTE_MODIFICAR.

Reglas de dominio:
  - Solo se pueden crear cohortes en carreras con estado=Activa (HTTP 422).
  - El trío (tenant_id, carrera_id, nombre) debe ser único (HTTP 409).
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models.carrera import CarreraEstado
from app.models.cohorte import Cohorte, CohorteEstado
from app.repositories.carrera_repo import CarreraRepository
from app.repositories.cohorte_repo import CohorteRepository
from app.schemas.cohorte import CohorteCreate, CohorteUpdate


class CohorteService:
    """Lógica de negocio para el ciclo de vida de Cohorte."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = CohorteRepository(session, tenant_id)
        self._carrera_repo = CarreraRepository(session, tenant_id)

    async def crear(
        self,
        body: CohorteCreate,
        actor_id: uuid.UUID,
    ) -> Cohorte:
        """Crear una nueva Cohorte en el tenant.

        Valida:
          1. La carrera referenciada existe en el tenant (404 si no).
          2. La carrera está en estado Activa (422 si está Inactiva).
          3. El nombre no está ya en uso en esa carrera (409 si duplicado).

        Args:
            body: DTO con carrera_id, nombre, anio, vig_desde, vig_hasta.
            actor_id: UUID del usuario que realiza la acción.

        Returns:
            La Cohorte creada.

        Raises:
            HTTPException(404): Carrera no encontrada en el tenant.
            HTTPException(422): La carrera referenciada está Inactiva.
            HTTPException(409): Ya existe una cohorte con ese nombre en la carrera.
        """
        # Verificar que la carrera exista en el tenant
        carrera = await self._carrera_repo.get_by_id(body.carrera_id)
        if carrera is None:
            raise HTTPException(
                status_code=404,
                detail=f"Carrera '{body.carrera_id}' no encontrada en este tenant",
            )

        # Verificar que la carrera esté activa
        if carrera.estado != CarreraEstado.activa:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"No se puede crear una cohorte en la carrera '{carrera.codigo}' "
                    "porque está Inactiva"
                ),
            )

        # Verificar unicidad (carrera_id, nombre) en el tenant
        existente = await self._repo.get_by_nombre_en_carrera(
            body.carrera_id, body.nombre
        )
        if existente is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Ya existe una cohorte con nombre '{body.nombre}' "
                    f"en la carrera '{carrera.codigo}'"
                ),
            )

        cohorte = Cohorte(
            carrera_id=body.carrera_id,
            nombre=body.nombre,
            anio=body.anio,
            vig_desde=body.vig_desde,
            vig_hasta=body.vig_hasta,
        )
        await self._repo.add(cohorte)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COHORTE_CREAR",
            detalle={
                "carrera_id": str(body.carrera_id),
                "nombre": body.nombre,
                "anio": body.anio,
            },
        )

        return cohorte

    async def obtener(self, cohorte_id: uuid.UUID) -> Cohorte:
        """Obtener una Cohorte por ID.

        Args:
            cohorte_id: UUID de la cohorte a buscar.

        Returns:
            La Cohorte encontrada.

        Raises:
            HTTPException(404): Si no existe o no pertenece al tenant.
        """
        cohorte = await self._repo.get_by_id(cohorte_id)
        if cohorte is None:
            raise HTTPException(status_code=404, detail="Cohorte no encontrada")
        return cohorte

    async def listar(
        self,
        carrera_id: uuid.UUID | None = None,
        estado: CohorteEstado | None = None,
    ) -> list[Cohorte]:
        """Listar cohortes del tenant con filtros opcionales.

        Args:
            carrera_id: Filtro opcional por carrera.
            estado: Filtro opcional por estado.

        Returns:
            Lista de Cohorte del tenant.
        """
        return await self._repo.list_by_filtro(carrera_id=carrera_id, estado=estado)

    async def actualizar(
        self,
        cohorte_id: uuid.UUID,
        body: CohorteUpdate,
        actor_id: uuid.UUID,
    ) -> Cohorte:
        """Actualizar parcialmente una Cohorte.

        Si se cambia el nombre, verifica que el nuevo nombre no exista en la
        misma carrera del tenant.

        Args:
            cohorte_id: UUID de la cohorte a modificar.
            body: DTO con los campos a actualizar.
            actor_id: UUID del usuario que realiza la acción.

        Returns:
            La Cohorte actualizada.

        Raises:
            HTTPException(404): Si la cohorte no existe.
            HTTPException(409): Si el nuevo nombre ya está en uso en esa carrera.
        """
        cohorte = await self.obtener(cohorte_id)

        # Verificar unicidad del nuevo nombre si se está cambiando
        if body.nombre is not None and body.nombre != cohorte.nombre:
            existente = await self._repo.get_by_nombre_en_carrera(
                cohorte.carrera_id, body.nombre
            )
            if existente is not None:
                raise HTTPException(
                    status_code=409,
                    detail=f"Ya existe una cohorte con nombre '{body.nombre}' en esa carrera",
                )

        cambios = body.model_dump(exclude_unset=True)
        await self._repo.update(cohorte, cambios)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COHORTE_MODIFICAR",
            detalle={"cohorte_id": str(cohorte_id), **{k: str(v) for k, v in cambios.items()}},
        )

        return cohorte
