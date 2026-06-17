"""
app/services/factura_service.py — Servicio de negocio para facturas de docentes (C-18).

Implementa ABM de comprobantes de honorarios para docentes facturantes.
  - Validación: usuario.facturador=True antes de crear
  - Unicidad (usuario_id, periodo) activa
  - Estado solo avanza pendiente → abonada (RN-39)
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.audit_repo import AuditRepository
from app.repositories.factura_repo import FacturaRepository
from app.repositories.usuario_repo import UsuarioRepository
from app.models.factura import FacturaEstado
from app.schemas.factura import FacturaConNombres, FacturaCreate, FacturaEstadoUpdate, FacturaOut


class FacturaService:
    """Servicio de negocio para el módulo de facturas de docentes."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._factura_repo = FacturaRepository(session, tenant_id)
        self._audit_repo = AuditRepository(session)

    async def listar(
        self,
        usuario_id: uuid.UUID | None = None,
        estado: FacturaEstado | None = None,
        periodo: str | None = None,
    ) -> list[FacturaConNombres]:
        rows = await self._factura_repo.list_filtrado_con_nombres(
            usuario_id=usuario_id, estado=estado, periodo=periodo
        )
        result = []
        for row in rows:
            f = row.factura
            result.append(FacturaConNombres(
                id=f.id,
                tenant_id=f.tenant_id,
                usuario_id=f.usuario_id,
                usuario_nombre=row.usuario_nombre or "",
                usuario_apellidos=row.usuario_apellidos or "",
                periodo=f.periodo,
                detalle=f.detalle,
                referencia_archivo=f.referencia_archivo,
                tamano_kb=f.tamano_kb,
                monto=f.monto,
                estado=f.estado,
                abonada_at=f.abonada_at,
                created_at=f.created_at,
                updated_at=f.updated_at,
            ))
        return result

    async def crear(self, actor_id: uuid.UUID, data: FacturaCreate) -> FacturaOut:
        """Crea una nueva factura.

        Valida que el usuario sea facturador y que no exista una factura activa
        para el mismo (usuario_id, periodo).
        """
        usuario = await UsuarioRepository(self._session, self._tenant_id).get_by_id(data.usuario_id)
        if usuario is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Usuario no encontrado.",
            )
        if not usuario.facturador:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El usuario no está habilitado para facturar.",
            )

        existing = await self._factura_repo.get_activa_usuario_periodo(
            data.usuario_id, data.periodo
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Ya existe una factura activa para el período {data.periodo}.",
            )

        obj = await self._factura_repo.create({
            "tenant_id": self._tenant_id,
            **data.model_dump(),
        })
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="FACTURA_CREAR",
            detalle={"id": str(obj.id), "usuario_id": str(data.usuario_id), "periodo": data.periodo},
        )
        return FacturaOut.model_validate(obj)

    async def cambiar_estado(
        self, actor_id: uuid.UUID, factura_id: uuid.UUID, data: FacturaEstadoUpdate
    ) -> FacturaOut:
        """Transiciona la factura a 'abonada' (único avance válido; RN-39)."""
        factura = await self._factura_repo.get_by_id(factura_id)
        if factura is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factura no encontrada.")

        if data.estado != FacturaEstado.abonada:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El estado solo puede avanzar a 'abonada'.",
            )
        if factura.estado == FacturaEstado.abonada:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La factura ya fue abonada.",
            )

        updated = await self._factura_repo.marcar_abonada(factura_id)
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="FACTURA_ABONAR",
            detalle={"id": str(factura_id), "estado_nuevo": "abonada"},
        )
        return FacturaOut.model_validate(updated)

    async def eliminar(self, actor_id: uuid.UUID, factura_id: uuid.UUID) -> None:
        """Soft delete de una factura (solo si estado == 'pendiente')."""
        factura = await self._factura_repo.get_by_id(factura_id)
        if factura is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factura no encontrada.")
        if factura.estado != FacturaEstado.pendiente:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Solo se puede eliminar una factura en estado 'pendiente'.",
            )
        await self._factura_repo.soft_delete(factura_id)
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="FACTURA_ELIMINAR",
            detalle={"id": str(factura_id)},
        )
