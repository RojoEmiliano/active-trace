"""
app/services/materia_service.py — Servicio de negocio para Materia (C-06).

Reglas de arquitectura:
  - No accede a la DB directamente — usa MateriaRepository.
  - No hace session.commit() — el router controla la transacción.
  - Verifica unicidad del código antes de insertar (HTTP 409).
  - Llama a audit() con MATERIA_CREAR / MATERIA_MODIFICAR.

Reglas de dominio:
  - El par (tenant_id, codigo) debe ser único en el tenant.
  - Una materia inactiva conserva sus datos históricos.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models.materia import Materia, MateriaEstado
from app.repositories.materia_repo import MateriaRepository
from app.schemas.materia import MateriaCreate, MateriaUpdate


class MateriaService:
    """Lógica de negocio para el ciclo de vida de Materia."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = MateriaRepository(session, tenant_id)

    async def crear(
        self,
        body: MateriaCreate,
        actor_id: uuid.UUID,
    ) -> Materia:
        """Crear una nueva Materia en el tenant.

        Verifica que el código no exista en el tenant.
        Registra MATERIA_CREAR en el audit log.

        Args:
            body: DTO con codigo y nombre.
            actor_id: UUID del usuario que realiza la acción.

        Returns:
            La Materia creada.

        Raises:
            HTTPException(409): Si ya existe una Materia con el mismo código.
        """
        existente = await self._repo.get_by_codigo(body.codigo)
        if existente is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Ya existe una materia con código '{body.codigo}' en este tenant",
            )

        materia = Materia(codigo=body.codigo, nombre=body.nombre, categoria=body.categoria)
        await self._repo.add(materia)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="MATERIA_CREAR",
            detalle={"codigo": body.codigo, "nombre": body.nombre},
        )

        return materia

    async def obtener(self, materia_id: uuid.UUID) -> Materia:
        """Obtener una Materia por ID.

        Args:
            materia_id: UUID de la materia a buscar.

        Returns:
            La Materia encontrada.

        Raises:
            HTTPException(404): Si no existe o no pertenece al tenant.
        """
        materia = await self._repo.get_by_id(materia_id)
        if materia is None:
            raise HTTPException(status_code=404, detail="Materia no encontrada")
        return materia

    async def listar(
        self, estado: MateriaEstado | None = None
    ) -> list[Materia]:
        """Listar materias del tenant, opcionalmente filtradas por estado.

        Args:
            estado: Filtro opcional de estado (Activa/Inactiva).

        Returns:
            Lista de Materia del tenant.
        """
        return await self._repo.list_by_estado(estado)

    async def actualizar(
        self,
        materia_id: uuid.UUID,
        body: MateriaUpdate,
        actor_id: uuid.UUID,
    ) -> Materia:
        """Actualizar parcialmente una Materia.

        Si se cambia el código, verifica que el nuevo código no exista en el tenant.
        Registra MATERIA_MODIFICAR en el audit log.

        Args:
            materia_id: UUID de la materia a modificar.
            body: DTO con los campos a actualizar.
            actor_id: UUID del usuario que realiza la acción.

        Returns:
            La Materia actualizada.

        Raises:
            HTTPException(404): Si la materia no existe.
            HTTPException(409): Si el nuevo código ya está en uso en el tenant.
        """
        materia = await self.obtener(materia_id)

        # Verificar unicidad del nuevo código si se está cambiando
        if body.codigo is not None and body.codigo != materia.codigo:
            existente = await self._repo.get_by_codigo(body.codigo)
            if existente is not None:
                raise HTTPException(
                    status_code=409,
                    detail=f"Ya existe una materia con código '{body.codigo}' en este tenant",
                )

        cambios = body.model_dump(exclude_none=True)
        await self._repo.update(materia, cambios)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="MATERIA_MODIFICAR",
            detalle={"materia_id": str(materia_id), **cambios},
        )

        return materia
