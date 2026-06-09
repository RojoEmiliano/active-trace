"""
app/services/monitor_service.py — Servicio de monitores de seguimiento académico (C-11).

Implementa las vistas de monitoreo por rol:
  - F2.7: Monitor general (solo COORDINADOR/ADMIN) — todos los alumnos del tenant
  - F2.8: Monitor de seguimiento (TUTOR/PROFESOR) — alumnos asignados al usuario
  - F2.9: Extensión de F2.8 para COORDINADOR/ADMIN con filtro de rango de fechas

Reglas:
  - El monitor general retorna 403 si el rol no es COORDINADOR o ADMIN.
    La verificación ocurre en este Service, no en el router guard.
  - El filtro de fechas (fecha_desde, fecha_hasta) aplica SOLO para COORDINADOR/ADMIN.
    Para TUTOR/PROFESOR, los parámetros de fecha son ignorados silenciosamente.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calificacion import Calificacion
from app.models.entrada_padron import EntradaPadron
from app.repositories.analisis_repo import AnalisisRepository
from app.schemas.monitores import MonitorEntradaSchema, MonitorFiltrosSchema

_ROLES_COORD_ADMIN = {"COORDINADOR", "ADMIN"}
_DEFAULT_UMBRAL_PCT = 60
_DEFAULT_VALORES_APROBATORIOS = ["Satisfactorio", "Supera lo esperado"]


class MonitorService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = AnalisisRepository(session, tenant_id)

    # ------------------------------------------------------------------
    # F2.7: Monitor general (solo COORDINADOR/ADMIN)
    # ------------------------------------------------------------------

    async def get_monitor_general(
        self,
        rol_nombre: str,
        filtros: MonitorFiltrosSchema,
    ) -> list[MonitorEntradaSchema]:
        """Vista transversal de todos los alumnos del tenant.

        Solo accesible para COORDINADOR o ADMIN (verificado aquí, no en el guard).
        Eleva HTTP 403 para otros roles.
        """
        if rol_nombre.upper() not in _ROLES_COORD_ADMIN:
            raise HTTPException(
                status_code=403,
                detail="Vista solo disponible para COORDINADOR o ADMIN",
            )

        # Si hay filtros de materia+cohorte, acotar; si no, tomar todo el tenant
        if filtros.materia_id and filtros.cohorte_id:
            entradas = await self._repo.get_entradas_padron_by_materia_cohorte(
                filtros.materia_id, filtros.cohorte_id
            )
            if filtros.fecha_desde or filtros.fecha_hasta:
                calificaciones = await self._repo.get_calificaciones_by_materia_cohorte_fecha(
                    filtros.materia_id, filtros.cohorte_id,
                    filtros.fecha_desde, filtros.fecha_hasta,
                )
            else:
                calificaciones = await self._repo.get_calificaciones_by_materia_cohorte(
                    filtros.materia_id, filtros.cohorte_id
                )
        else:
            entradas = await self._repo.get_entradas_padron_all_tenant()
            calificaciones = await self._repo.get_calificaciones_all_tenant()

        return _construir_monitor(entradas, calificaciones, filtros)

    # ------------------------------------------------------------------
    # F2.8 + F2.9: Monitor de seguimiento (por usuario, con filtro opcional)
    # ------------------------------------------------------------------

    async def get_monitor_seguimiento(
        self,
        usuario_id: uuid.UUID,
        rol_nombre: str,
        filtros: MonitorFiltrosSchema,
    ) -> list[MonitorEntradaSchema]:
        """Vista del estado de actividades de los alumnos asignados al usuario.

        El filtro de fechas solo aplica para COORDINADOR/ADMIN (F2.9).
        Para TUTOR/PROFESOR, las fechas se ignoran silenciosamente.
        """
        es_coord_admin = rol_nombre.upper() in _ROLES_COORD_ADMIN

        # Obtener asignaciones vigentes del usuario
        asignaciones = await self._repo.get_asignaciones_vigentes_by_usuario(usuario_id)

        if not asignaciones:
            return []

        # Recolectar entradas y calificaciones de todas sus asignaciones
        all_entradas: list[EntradaPadron] = []
        all_calificaciones: list[Calificacion] = []
        entradas_vistas: set[uuid.UUID] = set()

        for asig in asignaciones:
            if asig.materia_id is None or asig.cohorte_id is None:
                continue

            # Filtrar por materia/cohorte si se especificaron
            if filtros.materia_id and asig.materia_id != filtros.materia_id:
                continue
            if filtros.cohorte_id and asig.cohorte_id != filtros.cohorte_id:
                continue

            entradas = await self._repo.get_entradas_padron_by_materia_cohorte(
                asig.materia_id, asig.cohorte_id
            )
            for ep in entradas:
                if ep.id not in entradas_vistas:
                    all_entradas.append(ep)
                    entradas_vistas.add(ep.id)

            # Filtro de fechas: solo para COORDINADOR/ADMIN (F2.9)
            if es_coord_admin and (filtros.fecha_desde or filtros.fecha_hasta):
                cals = await self._repo.get_calificaciones_by_materia_cohorte_fecha(
                    asig.materia_id, asig.cohorte_id,
                    filtros.fecha_desde, filtros.fecha_hasta,
                )
            else:
                cals = await self._repo.get_calificaciones_by_materia_cohorte(
                    asig.materia_id, asig.cohorte_id
                )
            all_calificaciones.extend(cals)

        return _construir_monitor(all_entradas, all_calificaciones, filtros)


# ------------------------------------------------------------------
# Helpers internos
# ------------------------------------------------------------------

def _construir_monitor(
    entradas: list[EntradaPadron],
    calificaciones: list[Calificacion],
    filtros: MonitorFiltrosSchema,
) -> list[MonitorEntradaSchema]:
    """Construye la lista de MonitorEntradaSchema aplicando filtros."""
    # Índice de calificaciones por alumno
    cals_por_alumno: dict[uuid.UUID, list[Calificacion]] = defaultdict(list)
    todas_actividades_por_materia: dict[uuid.UUID | None, set[str]] = defaultdict(set)

    for cal in calificaciones:
        if cal.entrada_padron_id:
            cals_por_alumno[cal.entrada_padron_id].append(cal)
        if cal.materia_id:
            todas_actividades_por_materia[cal.materia_id].add(cal.actividad)

    resultado: list[MonitorEntradaSchema] = []

    for ep in entradas:
        # Filtros de texto
        if filtros.alumno_nombre and filtros.alumno_nombre.lower() not in (
            ep.nombre + " " + ep.apellidos
        ).lower():
            continue
        if filtros.comision and ep.comision and filtros.comision.lower() not in ep.comision.lower():
            continue

        cals = cals_por_alumno.get(ep.id, [])
        aprobadas = sum(1 for c in cals if c.aprobado)
        reprobadas = sum(1 for c in cals if not c.aprobado)

        # Sin calificar: actividades del sistema que este alumno no tiene
        # (calculado respecto a la materia de sus calificaciones)
        materia_ids_del_alumno: set[uuid.UUID | None] = {c.materia_id for c in cals}
        total_actividades_sistema = sum(
            len(todas_actividades_por_materia.get(mid, set()))
            for mid in materia_ids_del_alumno
        )
        sin_calificar = max(0, total_actividades_sistema - len(cals))

        total_actividades = len(cals)

        # Filtro de mínimo de actividades cumplidas
        if filtros.min_actividades is not None and aprobadas < filtros.min_actividades:
            continue

        # Atrasado: tiene sin calificar o reprobadas (RN-06 simplificado para monitor)
        atrasado = sin_calificar > 0 or reprobadas > 0

        # materia_id del alumno (primera, para display en monitor)
        mat_id = next((c.materia_id for c in cals), None)

        resultado.append(
            MonitorEntradaSchema(
                entrada_padron_id=ep.id,
                nombre=ep.nombre,
                apellidos=ep.apellidos,
                comision=ep.comision,
                materia_id=mat_id,
                total_actividades=total_actividades,
                aprobadas=aprobadas,
                reprobadas=reprobadas,
                sin_calificar=sin_calificar,
                atrasado=atrasado,
            )
        )

    return resultado
