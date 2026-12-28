"""
app/services/aviso_service.py — Servicio de negocio para avisos institucionales (C-15).

Implementa:
  - crear_aviso: valida, crea Aviso, audita AVISO_PUBLICAR
  - editar_aviso: verifica existencia, actualiza, audita AVISO_EDITAR
  - eliminar_aviso: soft delete, audita AVISO_ELIMINAR
  - get_feed: extrae contexto del usuario (roles/cohortes/materias) y delega al repo
  - confirmar_ack: verifica requiere_ack, crea/ignora ack, audita AVISO_ACK
  - get_contadores: retorna contadores derivados del repo

Reglas duras cumplidas:
  - tenant_id SIEMPRE desde la sesión (repo context), nunca del body
  - Identidad del usuario desde el actor_id del JWT, nunca del body
  - Auditoría: AVISO_PUBLICAR, AVISO_EDITAR, AVISO_ELIMINAR, AVISO_ACK
  - Sin hard delete
  - OQ-1: ALUMNOs sin asignación → roles_activos vacío → avisos PorRol vacíos en MVP
  - OQ-2: rol_destino IS NULL = visible a todos los roles autenticados
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asignacion import Asignacion
from app.models.aviso import Aviso, AvisoAlcance
from app.models.rol import Rol
from app.repositories.audit_repo import AuditRepository
from app.repositories.aviso_repo import AcknowledgmentRepository, AvisoRepository
from app.schemas.aviso import (
    AckResponseSchema,
    AvisoContadoresSchema,
    AvisoCreateSchema,
    AvisoResponseSchema,
    AvisoUpdateSchema,
)


class AvisoService:
    """Servicio de negocio para el módulo de avisos institucionales.

    Toda la lógica de dominio vive aquí. Los repositorios son el único acceso a BD.
    Los routers usan este servicio.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._aviso_repo = AvisoRepository(session, tenant_id)
        self._ack_repo = AcknowledgmentRepository(session)
        self._audit_repo = AuditRepository(session)

    # ------------------------------------------------------------------
    # Task 4.1 — crear_aviso
    # ------------------------------------------------------------------

    async def crear_aviso(
        self,
        actor_id: uuid.UUID,
        data: AvisoCreateSchema,
    ) -> AvisoResponseSchema:
        """Crea un aviso institucional y audita AVISO_PUBLICAR.

        Args:
            actor_id: ID del usuario autenticado (desde JWT).
            data: Payload validado de creación.

        Returns:
            AvisoResponseSchema con el aviso creado.
        """
        data_dict = data.model_dump()
        aviso = await self._aviso_repo.create(data_dict)

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="AVISO_PUBLICAR",
            detalle={
                "aviso_id": str(aviso.id),
                "titulo": aviso.titulo,
                "alcance": aviso.alcance.value,
            },
        )

        return AvisoResponseSchema.model_validate(aviso)

    # ------------------------------------------------------------------
    # Task 4.2 — editar_aviso
    # ------------------------------------------------------------------

    async def editar_aviso(
        self,
        actor_id: uuid.UUID,
        aviso_id: uuid.UUID,
        data: AvisoUpdateSchema,
    ) -> AvisoResponseSchema:
        """Edita un aviso existente del tenant y audita AVISO_EDITAR.

        Args:
            actor_id: ID del usuario autenticado.
            aviso_id: ID del aviso a editar.
            data: Payload de actualización (campos opcionales).

        Returns:
            AvisoResponseSchema con el aviso actualizado.

        Raises:
            HTTPException(404): Si el aviso no existe en el tenant.
        """
        data_dict = {k: v for k, v in data.model_dump().items() if v is not None}
        aviso = await self._aviso_repo.update(aviso_id, data_dict)
        if aviso is None:
            raise HTTPException(status_code=404, detail="Aviso no encontrado")

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="AVISO_EDITAR",
            detalle={"aviso_id": str(aviso_id)},
        )

        return AvisoResponseSchema.model_validate(aviso)

    # ------------------------------------------------------------------
    # Task 4.3 — eliminar_aviso
    # ------------------------------------------------------------------

    async def eliminar_aviso(
        self,
        actor_id: uuid.UUID,
        aviso_id: uuid.UUID,
    ) -> None:
        """Soft delete de un aviso del tenant y audita AVISO_ELIMINAR.

        El aviso queda con activo=False y deleted_at, pero sus acks permanecen.

        Args:
            actor_id: ID del usuario autenticado.
            aviso_id: ID del aviso a eliminar.

        Raises:
            HTTPException(404): Si el aviso no existe en el tenant.
        """
        aviso = await self._aviso_repo.get_by_id(aviso_id)
        if aviso is None:
            raise HTTPException(status_code=404, detail="Aviso no encontrado")

        # Soft delete: activo=False + deleted_at
        aviso.activo = False
        aviso.deleted_at = datetime.now(timezone.utc)
        self._session.add(aviso)
        await self._session.flush()

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="AVISO_ELIMINAR",
            detalle={"aviso_id": str(aviso_id)},
        )

    # ------------------------------------------------------------------
    # Task 4.4 — get_feed
    # ------------------------------------------------------------------

    async def get_feed(
        self,
        actor_id: uuid.UUID,
    ) -> list[AvisoResponseSchema]:
        """Retorna el feed de avisos vigentes y aplicables al usuario.

        Extrae roles, cohortes y materias del usuario desde sus Asignaciones
        (solo docentes/staff tienen Asignaciones; ALUMNOs no en MVP).

        Args:
            actor_id: ID del usuario autenticado.

        Returns:
            Lista de AvisoResponseSchema ordenada por orden ASC.
        """
        roles_activos, cohorte_ids, materia_ids = await self._extraer_contexto_usuario(actor_id)
        ahora = datetime.now(timezone.utc)

        avisos = await self._aviso_repo.get_feed(
            roles_activos=roles_activos,
            cohorte_ids=cohorte_ids,
            materia_ids=materia_ids,
            usuario_id=actor_id,
            ahora=ahora,
        )

        return [AvisoResponseSchema.model_validate(a) for a in avisos]

    async def listar_para_gestion(self) -> list[AvisoResponseSchema]:
        """Avisos no eliminados del tenant, sin filtrar por vigencia ni destinatario."""
        avisos = await self._aviso_repo.list_para_gestion()
        return [AvisoResponseSchema.model_validate(a) for a in avisos]

    # ------------------------------------------------------------------
    # Task 4.5 — confirmar_ack
    # ------------------------------------------------------------------

    async def confirmar_ack(
        self,
        actor_id: uuid.UUID,
        aviso_id: uuid.UUID,
    ) -> AckResponseSchema:
        """Confirma la lectura de un aviso. Idempotente.

        Verifica que el aviso exista en el tenant y tenga requiere_ack=True.
        Crea o ignora el AcknowledgmentAviso (ON CONFLICT DO NOTHING).
        Audita AVISO_ACK.

        Args:
            actor_id: ID del usuario autenticado.
            aviso_id: ID del aviso a confirmar.

        Returns:
            AckResponseSchema con aviso_id, usuario_id y confirmado_at.

        Raises:
            HTTPException(404): Si el aviso no existe en el tenant.
            HTTPException(422): Si el aviso no requiere confirmación.
        """
        aviso = await self._aviso_repo.get_by_id(aviso_id)
        if aviso is None:
            raise HTTPException(status_code=404, detail="Aviso no encontrado")

        if not aviso.requiere_ack:
            raise HTTPException(
                status_code=422,
                detail="El aviso no requiere confirmación de lectura",
            )

        confirmado_at = datetime.now(timezone.utc)
        ack = await self._ack_repo.create_or_ignore(
            aviso_id=aviso_id,
            usuario_id=actor_id,
            tenant_id=self._tenant_id,
            confirmado_at=confirmado_at,
        )

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="AVISO_ACK",
            detalle={
                "aviso_id": str(aviso_id),
                "usuario_id": str(actor_id),
            },
        )

        return AckResponseSchema(
            aviso_id=ack.aviso_id,
            usuario_id=ack.usuario_id,
            confirmado_at=ack.confirmado_at,
        )

    # ------------------------------------------------------------------
    # Task 4.6 — get_contadores
    # ------------------------------------------------------------------

    async def get_contadores(
        self,
        actor_id: uuid.UUID,
        aviso_id: uuid.UUID,
    ) -> AvisoContadoresSchema:
        """Retorna los contadores derivados de un aviso (para COORDINADOR/ADMIN).

        Los valores son calculados en tiempo real — no almacenados en Aviso.

        Args:
            actor_id: ID del usuario autenticado (para contexto de auditoría).
            aviso_id: ID del aviso del que se piden contadores.

        Returns:
            AvisoContadoresSchema con total_confirmados y total_destinatarios_estimados.

        Raises:
            HTTPException(404): Si el aviso no existe en el tenant.
        """
        aviso = await self._aviso_repo.get_by_id(aviso_id)
        if aviso is None:
            raise HTTPException(status_code=404, detail="Aviso no encontrado")

        total_confirmados = await self._aviso_repo.count_confirmados(aviso_id)
        total_destinatarios = await self._aviso_repo.count_destinatarios(aviso)

        return AvisoContadoresSchema(
            total_confirmados=total_confirmados,
            total_destinatarios_estimados=total_destinatarios,
        )

    # ------------------------------------------------------------------
    # Helpers privados
    # ------------------------------------------------------------------

    async def _extraer_contexto_usuario(
        self,
        usuario_id: uuid.UUID,
    ) -> tuple[list[str], list[uuid.UUID], list[uuid.UUID]]:
        """Extrae roles, cohortes y materias activos del usuario desde Asignaciones.

        OQ-1: ALUMNOs no tienen Asignacion en MVP → listas vacías →
          avisos PorRol no les llegan (comportamiento documentado, no bug).

        Args:
            usuario_id: ID del usuario autenticado.

        Returns:
            Tuple (roles_activos, cohorte_ids, materia_ids).
        """
        stmt = (
            select(Asignacion, Rol.nombre)
            .join(Rol, Asignacion.rol_id == Rol.id)
            .where(
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.usuario_id == usuario_id,
                Asignacion.deleted_at.is_(None),
            )
        )
        result = await self._session.execute(stmt)
        rows = result.all()

        roles_activos: list[str] = []
        cohorte_ids: list[uuid.UUID] = []
        materia_ids: list[uuid.UUID] = []

        for asignacion, rol_nombre in rows:
            if rol_nombre and rol_nombre not in roles_activos:
                roles_activos.append(rol_nombre)
            if asignacion.cohorte_id and asignacion.cohorte_id not in cohorte_ids:
                cohorte_ids.append(asignacion.cohorte_id)
            if asignacion.materia_id and asignacion.materia_id not in materia_ids:
                materia_ids.append(asignacion.materia_id)

        return roles_activos, cohorte_ids, materia_ids
