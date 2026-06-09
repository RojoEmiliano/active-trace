"""
app/services/auditoria_service.py — Lógica de negocio del panel de auditoría (C-19).

Responsabilidades:
  - Resolver el scope de visibilidad según el rol del actor:
      ADMIN / FINANZAS: acceso global al tenant (materia_ids=None)
      COORDINADOR: solo materias donde tiene asignación vigente (D-03)
  - Construir las agregaciones del panel llamando a AuditRepository
  - Construir el log paginado llamando a AuditRepository

D-03: El filtro de scope propio del COORDINADOR se aplica SIEMPRE en el
      repositorio; ningún parámetro de la request puede bypassearlo.
      La identidad y el tenant se resuelven desde la sesión JWT (actor_id /
      tenant_id pasados por el router desde current_user).
"""
from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.audit_repo import AuditRepository
from app.repositories.asignacion_repo import AsignacionRepository
from app.schemas.auditoria import (
    AccionesPorDiaSchema,
    AuditoriaLogQuerySchema,
    AuditoriaLogResponseSchema,
    AuditoriaPanelQuerySchema,
    AuditoriaPanelResponseSchema,
    AuditoriaLogItemSchema,
    ComunicacionPorDocenteSchema,
    InteraccionDocenteMateriaSchema,
)

# Rol cuyo scope debe acotarse a las materias propias (D-03)
_ROL_COORDINADOR = "COORDINADOR"


class AuditoriaService:
    """Servicio de lectura sobre audit_log.

    No expone métodos de escritura — este servicio es solo lectura (C-19).

    Args:
        session: Sesión async de SQLAlchemy.
        tenant_id: UUID del tenant del usuario autenticado.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._audit_repo = AuditRepository(session)

    # ---------------------------------------------------------------------- #
    # 3.2  — Resolver scope del COORDINADOR
    # ---------------------------------------------------------------------- #

    async def get_materia_ids_for_coordinador(
        self, actor_id: uuid.UUID
    ) -> list[uuid.UUID]:
        """Retorna los materia_ids de asignaciones vigentes del COORDINADOR.

        D-03: Se consulta la tabla asignaciones filtrando por usuario_id, vigentes
        (desde <= hoy AND (hasta IS NULL OR hasta >= hoy)), y se devuelven los
        materia_ids únicos. Si el COORDINADOR no tiene asignaciones vigentes,
        devuelve lista vacía — lo que produce cero resultados en el repositorio.
        """
        asig_repo = AsignacionRepository(self._session, self._tenant_id)
        asignaciones = await asig_repo.list_vigentes(usuario_id=actor_id)
        return list(
            {
                a.materia_id
                for a in asignaciones
                if a.materia_id is not None
            }
        )

    # ---------------------------------------------------------------------- #
    # 3.3  — Panel de métricas
    # ---------------------------------------------------------------------- #

    async def get_panel(
        self,
        *,
        actor_id: uuid.UUID,
        rol: str,
        query_params: AuditoriaPanelQuerySchema,
    ) -> AuditoriaPanelResponseSchema:
        """Devuelve las cuatro secciones del panel de métricas.

        Scope aplicado (D-03):
          - COORDINADOR → materia_ids de asignaciones vigentes (never overrideable)
          - ADMIN / FINANZAS / otros con permiso → materia_ids=None (sin filtro de scope)

        Los filtros opcionales (fecha_desde, fecha_hasta, materia_id, usuario_id)
        se aplican ADEMÁS del scope, nunca en lugar de él.
        """
        materia_ids = await self._resolve_scope(actor_id, rol)
        req_materia_id = query_params.materia_id

        # Resolver materia_ids efectivos integrando el scope y el filtro de la request:
        #   COORDINADOR + materia_id en request → intersectar (si no está en scope → vacío)
        #   COORDINADOR sin materia_id en request → usar scope directo
        #   ADMIN + materia_id en request → filtrar solo por esa materia
        #   ADMIN sin materia_id → materia_ids=None (sin filtro)
        if materia_ids is not None:
            # Scope COORDINADOR activo
            if req_materia_id is not None:
                # Intersectar: solo ver esa materia si está en el scope
                if req_materia_id in materia_ids:
                    materia_ids = [req_materia_id]
                else:
                    materia_ids = []  # fuera del scope → cero resultados
        else:
            # ADMIN/FINANZAS: sin scope, pero puede filtrar por una materia
            if req_materia_id is not None:
                materia_ids = [req_materia_id]

        common = dict(
            tenant_id=self._tenant_id,
            fecha_desde=query_params.fecha_desde,
            fecha_hasta=query_params.fecha_hasta,
            materia_ids=materia_ids,
        )

        acciones_raw = await self._audit_repo.metrics_acciones_por_dia(
            **common,  # type: ignore[arg-type]
        )
        comunicaciones_raw = await self._audit_repo.metrics_comunicaciones_por_docente(
            **common,  # type: ignore[arg-type]
        )
        interacciones_raw = await self._audit_repo.metrics_interacciones_por_docente_materia(
            **common,  # type: ignore[arg-type]
            usuario_id=query_params.usuario_id,
        )
        ultimas = await self._audit_repo.latest_actions(
            **common,  # type: ignore[arg-type]
            limit=query_params.limite,
            usuario_id=query_params.usuario_id,
        )

        return AuditoriaPanelResponseSchema(
            acciones_por_dia=[
                AccionesPorDiaSchema(fecha=r["fecha"], total=r["total"])
                for r in acciones_raw
            ],
            comunicaciones_por_docente=[
                ComunicacionPorDocenteSchema(
                    actor_id=r["actor_id"],
                    estado_comunicacion=r["estado_comunicacion"],
                    total=r["total"],
                )
                for r in comunicaciones_raw
            ],
            interacciones_por_docente_materia=[
                InteraccionDocenteMateriaSchema(
                    actor_id=r["actor_id"],
                    materia_id=r["materia_id"],
                    accion=r["accion"],
                    total=r["total"],
                )
                for r in interacciones_raw
            ],
            ultimas_acciones=[
                AuditoriaLogItemSchema.model_validate(e) for e in ultimas
            ],
        )

    # ---------------------------------------------------------------------- #
    # 3.4  — Log paginado
    # ---------------------------------------------------------------------- #

    async def get_log(
        self,
        *,
        actor_id: uuid.UUID,
        rol: str,
        query_params: AuditoriaLogQuerySchema,
    ) -> AuditoriaLogResponseSchema:
        """Retorna el log paginado con filtros.

        D-04: límite máximo 500. D-03: scope propio del COORDINADOR aplicado siempre.
        """
        materia_ids = await self._resolve_scope(actor_id, rol)

        items, total = await self._audit_repo.list_log(
            self._tenant_id,
            offset=query_params.offset,
            limit=query_params.limit,
            fecha_desde=query_params.fecha_desde,
            fecha_hasta=query_params.fecha_hasta,
            materia_id=query_params.materia_id,
            usuario_id=query_params.usuario_id,
            accion=query_params.accion,
            materia_ids=materia_ids,
        )

        return AuditoriaLogResponseSchema(
            items=[AuditoriaLogItemSchema.model_validate(e) for e in items],
            total=total,
        )

    # ---------------------------------------------------------------------- #
    # 3.5  — Helper de scope (D-03)
    # ---------------------------------------------------------------------- #

    async def _resolve_scope(
        self, actor_id: uuid.UUID, rol: str
    ) -> list[uuid.UUID] | None:
        """Retorna materia_ids del scope o None si no hay restricción.

        None  → sin filtro de scope (ADMIN, FINANZAS)
        []    → scope vacío (COORDINADOR sin materias) → cero resultados
        [..] → scope restringido (COORDINADOR con materias)

        D-03: nunca bypasseable por parámetros de la request.
        """
        if rol == _ROL_COORDINADOR:
            return await self.get_materia_ids_for_coordinador(actor_id)
        return None
