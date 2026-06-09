"""
app/services/fecha_academica_service.py — Servicio de negocio para FechaAcademica (C-17).

Reglas de arquitectura:
  - No accede a la DB directamente — usa FechaAcademicaRepository.
  - No hace session.commit() — el router controla la transacción.
  - Detecta duplicados activos y propaga 409 Conflict.
  - Genera fragmento LMS como operación de solo lectura (D4).

D3: la combinación (tenant_id, materia_id, cohorte_id, tipo, numero) debe ser única
    entre registros activos.
D4: generar_fragmento_lms devuelve texto markdown; no llama a ningún servicio externo.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fecha_academica import FechaAcademica, TipoFechaAcademica
from app.repositories.fecha_academica_repository import FechaAcademicaRepository
from app.schemas.fechas_academicas import FechaAcademicaCreate, FechaAcademicaUpdate


class FechaAcademicaService:
    """Lógica de negocio para el ciclo de vida de FechaAcademica."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = FechaAcademicaRepository(session, tenant_id)

    async def crear(self, body: FechaAcademicaCreate) -> FechaAcademica:
        """Crear una nueva fecha académica.

        Verifica unicidad de la combinación (materia, cohorte, tipo, numero) antes
        de insertar. Si ya existe una activa, retorna 409 Conflict.

        Args:
            body: DTO con los datos de la nueva fecha académica.

        Returns:
            La FechaAcademica creada (no commiteada).

        Raises:
            HTTPException(409): Si ya existe una fecha activa con la misma combinación.
        """
        duplicado = await self._repo.get_duplicado(
            body.materia_id, body.cohorte_id, body.tipo, body.numero
        )
        if duplicado is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Ya existe una fecha académica activa para "
                    f"{body.tipo.value} {body.numero} de esta materia/cohorte"
                ),
            )

        fecha = FechaAcademica(
            materia_id=body.materia_id,
            cohorte_id=body.cohorte_id,
            tipo=body.tipo,
            numero=body.numero,
            fecha=body.fecha,
            titulo=body.titulo,
            descripcion=body.descripcion,
            periodo=body.periodo,
        )
        await self._repo.add(fecha)
        await self._session.flush()
        return fecha

    async def obtener(self, fecha_id: uuid.UUID) -> FechaAcademica:
        """Obtener una fecha académica activa por ID.

        Args:
            fecha_id: UUID de la FechaAcademica.

        Returns:
            La FechaAcademica encontrada.

        Raises:
            HTTPException(404): Si no existe o ya fue eliminada.
        """
        fecha = await self._repo.get_by_id(fecha_id)
        if fecha is None:
            raise HTTPException(
                status_code=404,
                detail="Fecha académica no encontrada",
            )
        return fecha

    async def listar(
        self,
        materia_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
        tipo: TipoFechaAcademica | None = None,
        periodo: str | None = None,
    ) -> list[FechaAcademica]:
        """Listar fechas académicas activas del tenant con filtros opcionales.

        Args:
            materia_id: Filtrar por materia (opcional).
            cohorte_id: Filtrar por cohorte (opcional).
            tipo: Filtrar por tipo de evaluación (opcional).
            periodo: Filtrar por período informativo (opcional).

        Returns:
            Lista de FechaAcademica activas ordenadas por fecha ascendente.
        """
        return await self._repo.listar(
            materia_id=materia_id,
            cohorte_id=cohorte_id,
            tipo=tipo,
            periodo=periodo,
        )

    async def actualizar(
        self,
        fecha_id: uuid.UUID,
        body: FechaAcademicaUpdate,
    ) -> FechaAcademica:
        """Actualizar parcialmente una fecha académica (PATCH semántico).

        Solo se actualizan los campos provistos (no-None).

        Args:
            fecha_id: UUID de la FechaAcademica a modificar.
            body: DTO con los campos a actualizar.

        Returns:
            La FechaAcademica actualizada.

        Raises:
            HTTPException(404): Si no existe o ya fue eliminada.
        """
        fecha = await self.obtener(fecha_id)
        cambios = body.model_dump(exclude_none=True)
        await self._repo.actualizar(fecha, cambios)
        await self._session.flush()
        return fecha

    async def eliminar(self, fecha_id: uuid.UUID) -> None:
        """Soft delete de una fecha académica por ID.

        Args:
            fecha_id: UUID de la FechaAcademica a eliminar.

        Raises:
            HTTPException(404): Si no existe o ya fue eliminada.
        """
        eliminado = await self._repo.soft_delete(fecha_id)
        if not eliminado:
            raise HTTPException(
                status_code=404,
                detail="Fecha académica no encontrada o ya eliminada",
            )
        await self._session.flush()

    async def generar_fragmento_lms(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> str:
        """Genera un fragmento markdown con las fechas evaluativas para publicar en el LMS.

        Recupera las fechas activas de la combinación materia × cohorte, las ordena
        por fecha ascendente y genera una tabla markdown.

        Si no hay fechas, retorna cadena vacía.

        Args:
            materia_id: UUID de la Materia.
            cohorte_id: UUID de la Cohorte.

        Returns:
            Texto markdown con las fechas evaluativas, o cadena vacía si no hay fechas.
        """
        fechas = await self._repo.listar(
            materia_id=materia_id,
            cohorte_id=cohorte_id,
        )
        if not fechas:
            return ""

        lineas = [
            "| Tipo | N° | Fecha | Título |",
            "|------|----|-------|--------|",
        ]
        for f in fechas:
            fecha_str = f.fecha.strftime("%d/%m/%Y")
            lineas.append(
                f"| {f.tipo.value} | {f.numero} | {fecha_str} | {f.titulo} |"
            )
        return "\n".join(lineas)
