"""
app/repositories/aviso_repo.py — Repositorios para el módulo de avisos (C-15).

Clases:
  AvisoRepository          — CRUD tenant-scoped para Aviso + query de feed
  AcknowledgmentRepository — upsert idempotente de AcknowledgmentAviso

Reglas arquitectónicas:
  - tenant_id SIEMPRE desde el contexto del repositorio (nunca del request).
  - El feed aplica TODOS los filtros (vigencia, scope, ack) en SQL — no en memoria.
  - Contadores derivados (COUNT) — no campos desnormalizados.
  - ON CONFLICT DO NOTHING para acks (idempotencia a nivel de BD).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asignacion import Asignacion
from app.models.aviso import AcknowledgmentAviso, Aviso, AvisoAlcance
from app.repositories.base import BaseRepository


class AvisoRepository(BaseRepository[Aviso]):
    """Repository tenant-scoped para Aviso.

    Hereda CRUD básico de BaseRepository.
    Agrega métodos de dominio: get_feed, count_confirmados, count_destinatarios.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        super().__init__(Aviso, session, tenant_id)

    # ------------------------------------------------------------------
    # Task 3.1 — create / update / soft_delete (heredados + update propio)
    # ------------------------------------------------------------------

    async def create(self, data_dict: dict) -> Aviso:
        """Crea un nuevo Aviso con tenant_id del contexto.

        Args:
            data_dict: Dict con los campos del Aviso (sin tenant_id ni id).

        Returns:
            Aviso recién creado (con id asignado tras flush).
        """
        aviso = Aviso(**data_dict)
        await self.add(aviso)
        await self._session.flush()
        return aviso

    async def update(self, aviso_id: uuid.UUID, data_dict: dict) -> Aviso | None:
        """Actualiza campos de un Aviso existente del tenant.

        Args:
            aviso_id: ID del aviso a actualizar.
            data_dict: Dict con los campos a actualizar (solo los presentes).

        Returns:
            Aviso actualizado, o None si no existe en el tenant.
        """
        aviso = await self.get_by_id(aviso_id)
        if aviso is None:
            return None
        for key, value in data_dict.items():
            setattr(aviso, key, value)
        self._session.add(aviso)
        await self._session.flush()
        # updated_at lo calcula la base: hay que releerlo antes de serializar.
        await self._session.refresh(aviso)
        return aviso

    # ------------------------------------------------------------------
    # Task 3.2 — get_feed
    # ------------------------------------------------------------------

    async def list_para_gestion(self) -> list[Aviso]:
        """Avisos no eliminados del tenant, los más nuevos primero."""
        result = await self._session.execute(
            select(Aviso)
            .where(Aviso.tenant_id == self._tenant_id, Aviso.deleted_at.is_(None))
            .order_by(Aviso.inicio_en.desc())
        )
        return list(result.scalars().all())

    async def get_feed(
        self,
        roles_activos: list[str],
        cohorte_ids: list[uuid.UUID],
        materia_ids: list[uuid.UUID],
        usuario_id: uuid.UUID,
        ahora: datetime,
    ) -> list[Aviso]:
        """Retorna los avisos vigentes aplicables al usuario — filtrado en SQL.

        Aplica todos los filtros de RN-18, RN-19, RN-20:
          1. tenant_id del repositorio (row-level isolation).
          2. activo = true.
          3. inicio_en <= ahora AND (fin_en IS NULL OR fin_en >= ahora).
          4. Alcance:
             - Global: siempre incluido.
             - PorRol: rol_destino IN (roles_activos) O rol_destino IS NULL.
             - PorCohorte: cohorte_id IN (cohorte_ids del usuario).
             - PorMateria: materia_id IN (materia_ids del usuario).
          5. Si requiere_ack=true y usuario ya hizo ack → excluir (LEFT JOIN).

        Ordenado por orden ASC.

        OQ-2 resuelto: rol_destino IS NULL = visible a todos los roles.
        OQ-1 resuelto: ALUMNOs no tienen Asignacion → roles_activos vacío →
          avisos PorRol sin destinatarios (comportamiento documentado, no bug).

        Args:
            roles_activos: Lista de nombres de rol del usuario (de sus Asignaciones).
            cohorte_ids: Lista de IDs de cohorte del usuario.
            materia_ids: Lista de IDs de materia del usuario.
            usuario_id: ID del usuario autenticado.
            ahora: Timestamp actual (UTC).

        Returns:
            Lista de Aviso ordenada por orden ASC.
        """
        # Subconsulta: IDs de avisos ya confirmados por este usuario
        ack_subq = (
            select(AcknowledgmentAviso.aviso_id)
            .where(AcknowledgmentAviso.usuario_id == usuario_id)
            .scalar_subquery()
        )

        # Condición de alcance: OR de todas las variantes aplicables al usuario
        alcance_conditions = [
            # Global: aplica a todos
            Aviso.alcance == AvisoAlcance.global_,
            # PorRol: rol_destino IS NULL o está en los roles del usuario
            and_(
                Aviso.alcance == AvisoAlcance.por_rol,
                or_(
                    Aviso.rol_destino.is_(None),
                    Aviso.rol_destino.in_(roles_activos) if roles_activos else text("false"),
                ),
            ),
            # PorCohorte: cohorte_id del aviso está en las cohortes del usuario
            and_(
                Aviso.alcance == AvisoAlcance.por_cohorte,
                Aviso.cohorte_id.in_(cohorte_ids) if cohorte_ids else text("false"),
            ),
            # PorMateria: materia_id del aviso está en las materias del usuario
            and_(
                Aviso.alcance == AvisoAlcance.por_materia,
                Aviso.materia_id.in_(materia_ids) if materia_ids else text("false"),
            ),
        ]

        stmt = (
            select(Aviso)
            .where(
                Aviso.tenant_id == self._tenant_id,
                Aviso.activo.is_(True),
                Aviso.deleted_at.is_(None),
                Aviso.inicio_en <= ahora,
                or_(
                    Aviso.fin_en.is_(None),
                    Aviso.fin_en >= ahora,
                ),
                or_(*alcance_conditions),
                # Excluir avisos ya confirmados cuando requieren ack
                or_(
                    Aviso.requiere_ack.is_(False),
                    Aviso.id.not_in(ack_subq),
                ),
            )
            .order_by(Aviso.orden.asc())
        )

        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Task 3.3 — count_confirmados / count_destinatarios
    # ------------------------------------------------------------------

    async def count_confirmados(self, aviso_id: uuid.UUID) -> int:
        """Cuenta los acks confirmados para un aviso (COUNT derivado, no desnormalizado).

        Args:
            aviso_id: ID del aviso.

        Returns:
            Número de AcknowledgmentAviso para este aviso.
        """
        stmt = select(func.count(AcknowledgmentAviso.id)).where(
            AcknowledgmentAviso.aviso_id == aviso_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() or 0

    async def count_destinatarios(self, aviso: Aviso) -> int:
        """Estima el total de destinatarios según el scope del aviso.

        La estimación es en tiempo real (no almacenada). Los valores pueden
        cambiar si nuevas asignaciones o cohortes se agregan.

        - Global: total de usuarios activos del tenant.
        - PorRol: usuarios con asignación activa y rol_destino == aviso.rol_destino.
        - PorCohorte: usuarios con asignación activa en la cohorte del aviso.
        - PorMateria: usuarios con asignación activa en la materia del aviso.

        Args:
            aviso: Objeto Aviso para determinar el scope.

        Returns:
            Número estimado de destinatarios.
        """
        from app.models.usuario import Usuario

        if aviso.alcance == AvisoAlcance.global_:
            stmt = select(func.count(Usuario.id)).where(
                Usuario.tenant_id == self._tenant_id,
                Usuario.deleted_at.is_(None),
            )
            result = await self._session.execute(stmt)
            return result.scalar_one() or 0

        if aviso.alcance == AvisoAlcance.por_rol:
            if aviso.rol_destino is None:
                # rol_destino IS NULL = todos los roles → igual que Global
                stmt = select(func.count(Usuario.id)).where(
                    Usuario.tenant_id == self._tenant_id,
                    Usuario.deleted_at.is_(None),
                )
                result = await self._session.execute(stmt)
                return result.scalar_one() or 0

            from app.models.rol import Rol
            # Contar usuarios únicos con asignación activa al rol_destino
            stmt = (
                select(func.count(func.distinct(Asignacion.usuario_id)))
                .join(Rol, Asignacion.rol_id == Rol.id)
                .where(
                    Asignacion.tenant_id == self._tenant_id,
                    Asignacion.deleted_at.is_(None),
                    Rol.nombre == aviso.rol_destino,
                )
            )
            result = await self._session.execute(stmt)
            return result.scalar_one() or 0

        if aviso.alcance == AvisoAlcance.por_cohorte and aviso.cohorte_id is not None:
            stmt = (
                select(func.count(func.distinct(Asignacion.usuario_id)))
                .where(
                    Asignacion.tenant_id == self._tenant_id,
                    Asignacion.deleted_at.is_(None),
                    Asignacion.cohorte_id == aviso.cohorte_id,
                )
            )
            result = await self._session.execute(stmt)
            return result.scalar_one() or 0

        if aviso.alcance == AvisoAlcance.por_materia and aviso.materia_id is not None:
            stmt = (
                select(func.count(func.distinct(Asignacion.usuario_id)))
                .where(
                    Asignacion.tenant_id == self._tenant_id,
                    Asignacion.deleted_at.is_(None),
                    Asignacion.materia_id == aviso.materia_id,
                )
            )
            result = await self._session.execute(stmt)
            return result.scalar_one() or 0

        return 0


class AcknowledgmentRepository:
    """Repository para AcknowledgmentAviso.

    No hereda BaseRepository porque AcknowledgmentAviso no tiene soft delete
    y el upsert usa ON CONFLICT DO NOTHING (no soportado por BaseRepository).
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_or_ignore(
        self,
        aviso_id: uuid.UUID,
        usuario_id: uuid.UUID,
        tenant_id: uuid.UUID,
        confirmado_at: datetime,
    ) -> AcknowledgmentAviso:
        """Inserta un ack idempotente via ON CONFLICT DO NOTHING.

        Si ya existe (aviso_id, usuario_id), retorna el registro existente
        sin error ni duplicado (D4 del design.md).

        Args:
            aviso_id: ID del aviso confirmado.
            usuario_id: ID del usuario que confirma.
            tenant_id: Tenant del usuario (para row-level isolation).
            confirmado_at: Timestamp de la confirmación (UTC).

        Returns:
            AcknowledgmentAviso (existente o recién creado).
        """
        new_id = uuid.uuid4()
        stmt = (
            pg_insert(AcknowledgmentAviso)
            .values(
                id=new_id,
                aviso_id=aviso_id,
                usuario_id=usuario_id,
                tenant_id=tenant_id,
                confirmado_at=confirmado_at,
            )
            .on_conflict_do_nothing(
                constraint="uq_acknowledgment_aviso_aviso_usuario",
            )
        )
        await self._session.execute(stmt)
        await self._session.flush()

        # Retornar el registro (puede ser el nuevo o el existente)
        result = await self._session.execute(
            select(AcknowledgmentAviso).where(
                AcknowledgmentAviso.aviso_id == aviso_id,
                AcknowledgmentAviso.usuario_id == usuario_id,
            )
        )
        return result.scalar_one()
