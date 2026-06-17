"""
app/api/v1/routers/analisis.py — Endpoints de análisis académico (C-11).

Endpoints:
  GET /api/v1/analisis/atrasados          → list[AlumnoAtrasadoSchema]
  GET /api/v1/analisis/ranking            → list[RankingItemSchema]
  GET /api/v1/analisis/reporte            → ReporteRapidoSchema
  GET /api/v1/analisis/notas-finales      → list[NotaFinalSchema] | StreamingResponse (CSV)
  GET /api/v1/analisis/tps-sin-corregir   → list[TpSinCorregirSchema] | StreamingResponse (CSV)

Guard: todos requieren permiso 'atrasados:ver'.
Lógica de negocio delegada a AnalisisService.
"""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import require_permission
from app.models.usuario import Usuario
from app.schemas.analisis import (
    AlumnoAtrasadoSchema,
    NotaFinalSchema,
    RankingItemSchema,
    ReporteRapidoSchema,
    TpSinCorregirSchema,
)
from app.services.analisis_service import AnalisisService

router = APIRouter(prefix="/api/v1/analisis", tags=["analisis"])


@router.get("/atrasados", response_model=list[AlumnoAtrasadoSchema])
async def get_atrasados(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    asignacion_id: uuid.UUID | None = Query(default=None),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AlumnoAtrasadoSchema]:
    """Calcula alumnos atrasados según RN-06 (actividades faltantes o nota < umbral).

    El parámetro opcional `asignacion_id` permite seleccionar el umbral de una asignación
    específica. Si se omite, se aplica el primer umbral encontrado (comportamiento legacy,
    retrocompatible). El frontend debería proveer `asignacion_id` cuando lo conoce para
    garantizar resultados determinísticos en escenarios multi-docente.
    """
    service = AnalisisService(session, current_user.tenant_id)
    return await service.calcular_atrasados(materia_id, cohorte_id, asignacion_id=asignacion_id)


@router.get("/ranking", response_model=list[RankingItemSchema])
async def get_ranking(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[RankingItemSchema]:
    """Ranking de alumnos por actividades aprobadas (RN-09: excluye sin ninguna aprobada)."""
    service = AnalisisService(session, current_user.tenant_id)
    return await service.calcular_ranking(materia_id, cohorte_id)


@router.get("/reporte", response_model=ReporteRapidoSchema)
async def get_reporte_rapido(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ReporteRapidoSchema:
    """Métricas consolidadas de una materia/cohorte (totales, atrasados, tasa de aprobación)."""
    service = AnalisisService(session, current_user.tenant_id)
    return await service.calcular_reporte_rapido(materia_id, cohorte_id)


@router.get("/notas-finales", response_model=None)
async def get_notas_finales(
    materia_id: uuid.UUID = Query(...),
    cohorte_id: uuid.UUID = Query(...),
    formato: str = Query(default="json"),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Nota final agrupada por alumno. ?formato=csv devuelve archivo descargable."""
    service = AnalisisService(session, current_user.tenant_id)
    datos = await service.calcular_notas_finales(materia_id, cohorte_id)

    if formato.lower() == "csv":
        return _notas_finales_csv(datos, materia_id)

    return datos


@router.get("/tps-sin-corregir", response_model=None)
async def get_tps_sin_corregir(
    materia_id: uuid.UUID = Query(...),
    asignacion_id: uuid.UUID = Query(...),
    formato: str = Query(default="json"),
    finalizados: list[str] = Query(default=[]),
    _: None = Depends(require_permission("atrasados:ver")),
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """TPs textuales finalizados en LMS sin calificación (RN-07, RN-08).

    El parámetro 'finalizados' acepta strings en formato 'email::actividad'
    o 'email::actividad::fecha_finalizacion_lms'.
    ?formato=csv devuelve archivo descargable.
    """
    # Parsear el parámetro de finalizados (formato: email::actividad o email::actividad::fecha)
    finalizacion_lms: list[dict] = []
    for item_str in finalizados:
        parts = item_str.split("::")
        if len(parts) >= 2:
            entry: dict = {"alumno_email": parts[0], "actividad": parts[1]}
            if len(parts) >= 3:
                entry["fecha_finalizacion_lms"] = parts[2]
            finalizacion_lms.append(entry)

    service = AnalisisService(session, current_user.tenant_id)
    datos = await service.calcular_tps_sin_corregir(materia_id, asignacion_id, finalizacion_lms)

    if formato.lower() == "csv":
        return _tps_sin_corregir_csv(datos, materia_id)

    return datos


# ------------------------------------------------------------------
# Helpers de exportación CSV
# ------------------------------------------------------------------

def _notas_finales_csv(
    datos: list[NotaFinalSchema],
    materia_id: uuid.UUID,
) -> StreamingResponse:
    """Genera CSV de notas finales."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["entrada_padron_id", "nombre", "apellidos", "actividades", "nota_promedio", "aprobado_final"])
    for item in datos:
        writer.writerow([
            str(item.entrada_padron_id),
            item.nombre,
            item.apellidos,
            "|".join(item.actividades),
            item.nota_promedio if item.nota_promedio is not None else "",
            item.aprobado_final,
        ])
    buf.seek(0)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"notas_finales_{materia_id}_{ts}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _tps_sin_corregir_csv(
    datos: list[TpSinCorregirSchema],
    materia_id: uuid.UUID,
) -> StreamingResponse:
    """Genera CSV de TPs sin corregir."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["entrada_padron_id", "alumno_email", "actividad", "fecha_finalizacion_lms"])
    for item in datos:
        writer.writerow([
            str(item.entrada_padron_id) if item.entrada_padron_id else "",
            item.alumno_email,
            item.actividad,
            item.fecha_finalizacion_lms or "",
        ])
    buf.seek(0)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"tps_sin_corregir_{materia_id}_{ts}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
