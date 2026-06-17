"""
app/services/analisis_service.py — Servicio de análisis académico (C-11).

Implementa las reglas de negocio de análisis sobre Calificacion y UmbralMateria:
  - RN-06: alumno atrasado = actividades faltantes OR nota < umbral
  - RN-07: TPs sin corregir = actividades textuales finalizadas en LMS sin calificación
  - RN-08: RN-07 aplica SOLO a escala textual (actividades numéricas excluidas)
  - RN-09: ranking incluye SOLO alumnos con ≥1 actividad aprobada

El cómputo ocurre en memoria sobre datos traídos por AnalisisRepository.
Los repositories devuelven datos crudos; el Service computa y devuelve DTOs.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calificacion import Calificacion
from app.models.entrada_padron import EntradaPadron
from app.repositories.analisis_repo import AnalisisRepository
from app.schemas.analisis import (
    AlumnoAtrasadoSchema,
    NotaFinalSchema,
    RankingItemSchema,
    ReporteRapidoSchema,
    TpSinCorregirSchema,
)

_DEFAULT_UMBRAL_PCT = 60
_DEFAULT_VALORES_APROBATORIOS = ["Satisfactorio", "Supera lo esperado"]


class AnalisisService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = AnalisisRepository(session, tenant_id)

    # ------------------------------------------------------------------
    # RN-06: Alumnos atrasados
    # ------------------------------------------------------------------

    async def calcular_atrasados(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        asignacion_id: uuid.UUID | None = None,
    ) -> list[AlumnoAtrasadoSchema]:
        """Calcula alumnos atrasados según RN-06.

        Un alumno está atrasado si:
          - Tiene actividades en el padrón pero sin calificación registrada (faltante), O
          - Tiene nota registrada pero inferior al umbral configurado (insuficiente).

        Args:
            materia_id: ID de la materia.
            cohorte_id: ID de la cohorte.
            asignacion_id: Si se provee, usa el umbral de esa asignación específica.
                Si no se provee, aplica el primer umbral disponible (comportamiento legacy,
                no determinístico en escenarios multi-docente).
        """
        entradas = await self._repo.get_entradas_padron_by_materia_cohorte(materia_id, cohorte_id)
        calificaciones = await self._repo.get_calificaciones_by_materia_cohorte(materia_id, cohorte_id)

        umbral_pct, valores_aprobatorios = await self._get_umbral_defaults(
            materia_id, cohorte_id, asignacion_id=asignacion_id
        )

        # Actividades conocidas del sistema para esta materia+cohorte
        todas_actividades: set[str] = {c.actividad for c in calificaciones}

        # Calificaciones por alumno: {entrada_padron_id -> [Calificacion]}
        cals_por_alumno: dict[uuid.UUID, list[Calificacion]] = defaultdict(list)
        for cal in calificaciones:
            if cal.entrada_padron_id is not None:
                cals_por_alumno[cal.entrada_padron_id].append(cal)

        atrasados: list[AlumnoAtrasadoSchema] = []

        for ep in entradas:
            cals = cals_por_alumno.get(ep.id, [])
            actividades_del_alumno = {c.actividad for c in cals}

            # Actividades faltantes: en el sistema pero sin calificación para este alumno
            faltantes = sorted(todas_actividades - actividades_del_alumno)

            # Actividades con nota insuficiente
            insuficientes = []
            for cal in cals:
                if not _es_aprobado(cal, umbral_pct, valores_aprobatorios):
                    insuficientes.append(cal.actividad)

            if faltantes or insuficientes:
                # Determinar motivo dominante
                if faltantes:
                    motivo = "actividad_faltante"
                else:
                    motivo = "nota_insuficiente"

                atrasados.append(
                    AlumnoAtrasadoSchema(
                        entrada_padron_id=ep.id,
                        nombre=ep.nombre,
                        apellidos=ep.apellidos,
                        motivo=motivo,
                        actividades_faltantes=faltantes,
                        actividades_insuficientes=sorted(insuficientes),
                    )
                )

        return atrasados

    # ------------------------------------------------------------------
    # RN-09: Ranking de actividades aprobadas
    # ------------------------------------------------------------------

    async def calcular_ranking(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> list[RankingItemSchema]:
        """Ranking de alumnos por actividades aprobadas (RN-09).

        Solo incluye alumnos con ≥1 actividad aprobada, ordenados desc.
        """
        calificaciones = await self._repo.get_calificaciones_by_materia_cohorte(materia_id, cohorte_id)
        entradas = await self._repo.get_entradas_padron_by_materia_cohorte(materia_id, cohorte_id)

        umbral_pct, valores_aprobatorios = await self._get_umbral_defaults(materia_id, cohorte_id)

        # Contar aprobadas por alumno
        aprobadas_por_alumno: dict[uuid.UUID, int] = defaultdict(int)
        for cal in calificaciones:
            if cal.entrada_padron_id is not None:
                if _es_aprobado(cal, umbral_pct, valores_aprobatorios):
                    aprobadas_por_alumno[cal.entrada_padron_id] += 1

        # Construir índice de entradas
        entradas_idx: dict[uuid.UUID, EntradaPadron] = {ep.id: ep for ep in entradas}

        # Filtrar: solo alumnos con ≥1 aprobada (RN-09)
        items: list[tuple[uuid.UUID, int]] = [
            (ep_id, count)
            for ep_id, count in aprobadas_por_alumno.items()
            if count >= 1
        ]

        # Ordenar descendente
        items.sort(key=lambda x: x[1], reverse=True)

        ranking: list[RankingItemSchema] = []
        for posicion, (ep_id, aprobadas) in enumerate(items, start=1):
            ep = entradas_idx.get(ep_id)
            if ep is None:
                continue
            ranking.append(
                RankingItemSchema(
                    entrada_padron_id=ep_id,
                    nombre=ep.nombre,
                    apellidos=ep.apellidos,
                    aprobadas=aprobadas,
                    posicion=posicion,
                )
            )

        return ranking

    # ------------------------------------------------------------------
    # Reporte rápido (métricas consolidadas)
    # ------------------------------------------------------------------

    async def calcular_reporte_rapido(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> ReporteRapidoSchema:
        """Métricas consolidadas para una materia+cohorte."""
        entradas = await self._repo.get_entradas_padron_by_materia_cohorte(materia_id, cohorte_id)
        calificaciones = await self._repo.get_calificaciones_by_materia_cohorte(materia_id, cohorte_id)

        total_alumnos = len(entradas)

        if total_alumnos == 0 or not calificaciones:
            return ReporteRapidoSchema(
                total_alumnos=total_alumnos,
                total_atrasados=0,
                total_aprobados=0,
                tasa_aprobacion=0.0,
                sin_datos=True,
            )

        umbral_pct, valores_aprobatorios = await self._get_umbral_defaults(materia_id, cohorte_id)

        # Alumnos con al menos una actividad aprobada
        aprobados_ids: set[uuid.UUID] = set()
        for cal in calificaciones:
            if cal.entrada_padron_id and _es_aprobado(cal, umbral_pct, valores_aprobatorios):
                aprobados_ids.add(cal.entrada_padron_id)

        # Alumnos atrasados (RN-06 simplificado): quienes no tienen todas aprobadas
        todas_actividades = {c.actividad for c in calificaciones}
        cals_por_alumno: dict[uuid.UUID, list[Calificacion]] = defaultdict(list)
        for cal in calificaciones:
            if cal.entrada_padron_id:
                cals_por_alumno[cal.entrada_padron_id].append(cal)

        atrasados_count = 0
        for ep in entradas:
            cals = cals_por_alumno.get(ep.id, [])
            actividades_del_alumno = {c.actividad for c in cals}
            faltantes = todas_actividades - actividades_del_alumno
            insuficientes = [
                c for c in cals
                if not _es_aprobado(c, umbral_pct, valores_aprobatorios)
            ]
            if faltantes or insuficientes:
                atrasados_count += 1

        total_aprobados = len(aprobados_ids)
        tasa = (total_aprobados / total_alumnos * 100.0) if total_alumnos > 0 else 0.0

        return ReporteRapidoSchema(
            total_alumnos=total_alumnos,
            total_atrasados=atrasados_count,
            total_aprobados=total_aprobados,
            tasa_aprobacion=round(tasa, 2),
            sin_datos=False,
        )

    # ------------------------------------------------------------------
    # Notas finales agrupadas
    # ------------------------------------------------------------------

    async def calcular_notas_finales(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> list[NotaFinalSchema]:
        """Agrupa actividades por alumno y calcula nota promedio final."""
        entradas = await self._repo.get_entradas_padron_by_materia_cohorte(materia_id, cohorte_id)
        calificaciones = await self._repo.get_calificaciones_by_materia_cohorte(materia_id, cohorte_id)

        umbral_pct, valores_aprobatorios = await self._get_umbral_defaults(materia_id, cohorte_id)

        cals_por_alumno: dict[uuid.UUID, list[Calificacion]] = defaultdict(list)
        for cal in calificaciones:
            if cal.entrada_padron_id:
                cals_por_alumno[cal.entrada_padron_id].append(cal)

        resultados: list[NotaFinalSchema] = []
        for ep in entradas:
            cals = cals_por_alumno.get(ep.id, [])
            actividades = [c.actividad for c in cals]

            # Promedio sobre notas numéricas disponibles
            notas_numericas = [c.nota_numerica for c in cals if c.nota_numerica is not None]
            promedio = sum(notas_numericas) / len(notas_numericas) if notas_numericas else None

            # Aprobado final: todas las actividades aprobadas
            aprobado_final = all(
                _es_aprobado(c, umbral_pct, valores_aprobatorios) for c in cals
            ) if cals else False

            resultados.append(
                NotaFinalSchema(
                    entrada_padron_id=ep.id,
                    nombre=ep.nombre,
                    apellidos=ep.apellidos,
                    actividades=actividades,
                    nota_promedio=round(promedio, 2) if promedio is not None else None,
                    aprobado_final=aprobado_final,
                )
            )

        return resultados

    # ------------------------------------------------------------------
    # RN-07 / RN-08: TPs sin corregir (solo textuales)
    # ------------------------------------------------------------------

    async def calcular_tps_sin_corregir(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
        finalizacion_lms: list[dict],
    ) -> list[TpSinCorregirSchema]:
        """Cruza reporte de finalización LMS con calificaciones registradas.

        Solo aplica a actividades de escala textual (RN-08).
        finalizacion_lms: lista de dicts con keys 'alumno_email', 'actividad',
                          y opcionalmente 'fecha_finalizacion_lms'.
        """
        from app.repositories.entrada_padron_repo import EntradaPadronRepository
        from app.core.security import compute_email_lookup_hash

        ep_repo = EntradaPadronRepository(self._session, self._tenant_id)

        # Calificaciones existentes para esta asignacion
        calificaciones = await self._repo.get_calificaciones_by_asignacion(materia_id, asignacion_id)

        # Construir set de (entrada_padron_id, actividad) ya calificados
        calificadas: set[tuple[str, str]] = set()
        for cal in calificaciones:
            if cal.entrada_padron_id is not None:
                calificadas.add((str(cal.entrada_padron_id), cal.actividad))

        # Actividades numéricas (excluidas por RN-08)
        actividades_numericas: set[str] = {
            cal.actividad
            for cal in calificaciones
            if cal.nota_numerica is not None
        }

        pendientes: list[TpSinCorregirSchema] = []
        for item in finalizacion_lms:
            email = item.get("alumno_email", "")
            actividad = item.get("actividad", "")

            # RN-08: excluir actividades numéricas
            if actividad in actividades_numericas:
                continue

            # Buscar entrada del padrón por email
            lookup_hash = compute_email_lookup_hash(email.lower().strip())
            ep = await ep_repo.get_by_hash(lookup_hash)
            ep_id = str(ep.id) if ep else None

            # Si no tiene calificación registrada → es TP sin corregir
            if ep_id is None or (ep_id, actividad) not in calificadas:
                pendientes.append(
                    TpSinCorregirSchema(
                        entrada_padron_id=ep.id if ep else None,
                        alumno_email=email,
                        actividad=actividad,
                        fecha_finalizacion_lms=item.get("fecha_finalizacion_lms"),
                    )
                )

        return pendientes

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------

    async def _get_umbral_defaults(
        self,
        materia_id: uuid.UUID,
        cohorte_id: uuid.UUID,
        asignacion_id: uuid.UUID | None = None,
    ) -> tuple[int, list[str]]:
        """Obtiene umbral_pct y valores_aprobatorios para una materia+cohorte.

        Args:
            materia_id: ID de la materia.
            cohorte_id: ID de la cohorte.
            asignacion_id: Si se provee, consulta el UmbralMateria de esa asignación
                directamente (determinístico). Si no hay umbral configurado para ella,
                retorna los valores default.
                Si es None, aplica el fallback legacy: busca la primera asignación
                disponible para la materia+cohorte (no determinístico en escenarios
                multi-docente — comportamiento MVP documentado).

        Returns:
            Tuple (umbral_pct, valores_aprobatorios).
        """
        if asignacion_id is not None:
            # Ruta determinística: umbral de la asignación específica
            umbral = await self._repo.get_umbral_by_asignacion(asignacion_id)
            if umbral:
                return umbral.umbral_pct, umbral.valores_aprobatorios
            return _DEFAULT_UMBRAL_PCT, list(_DEFAULT_VALORES_APROBATORIOS)

        # Legacy fallback: primer umbral disponible (no determinístico si hay múltiples asignaciones)
        from sqlalchemy import select
        from app.models.asignacion import Asignacion

        stmt = select(Asignacion.id).where(
            Asignacion.tenant_id == self._tenant_id,
            Asignacion.materia_id == materia_id,
            Asignacion.cohorte_id == cohorte_id,
            Asignacion.deleted_at.is_(None),
        ).limit(1)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()

        if row is not None:
            umbral = await self._repo.get_umbral_by_asignacion(row)
            if umbral:
                return umbral.umbral_pct, umbral.valores_aprobatorios

        return _DEFAULT_UMBRAL_PCT, list(_DEFAULT_VALORES_APROBATORIOS)


# ------------------------------------------------------------------
# Helpers puros (sin estado, testables independientemente)
# ------------------------------------------------------------------

def _es_aprobado(
    cal: Calificacion,
    umbral_pct: int,
    valores_aprobatorios: list[str],
) -> bool:
    """Evalúa si una Calificacion es aprobada según el umbral.

    La comparación numérica normaliza ambos operandos a Decimal(str(x)) para
    evitar errores de representación de punto flotante cuando nota_numerica
    proviene de una columna NUMERIC o de una fuente float upstream.
    Un alumno con nota exactamente igual al umbral es considerado aprobado.
    """
    if cal.nota_numerica is not None:
        return Decimal(str(cal.nota_numerica)) >= Decimal(str(umbral_pct))
    if cal.nota_textual is not None:
        return cal.nota_textual.strip() in valores_aprobatorios
    return False


def _es_escala_textual(cal: Calificacion) -> bool:
    """True si la calificación es de escala textual (RN-08)."""
    return cal.nota_numerica is None and cal.nota_textual is not None
