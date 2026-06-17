"""
app/services/calificacion_service.py — Operaciones de calificaciones (C-10).

Operaciones:
  - preview: parsea archivo sin persistir, retorna actividades detectadas + muestra
  - cargar: parse → filtra actividades → crea Calificacion con aprobado derivado → audit
  - importar_finalizacion: parsea reporte de finalización, cruza con Calificacion existente
  - listar: lista calificaciones de una asignación
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models.calificacion import Calificacion, OrigenCalificacion
from app.models.umbral_materia import UmbralMateria, _DEFAULT_VALORES_APROBATORIOS
from app.repositories.calificacion_repo import CalificacionRepository
from app.repositories.entrada_padron_repo import EntradaPadronRepository
from app.repositories.umbral_materia_repo import UmbralMateriaRepository
from app.services.calificacion_parser import parse_calificacion_file

_DEFAULT_UMBRAL_PCT = 60


class CalificacionService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._cal_repo = CalificacionRepository(session, tenant_id)
        self._ep_repo = EntradaPadronRepository(session, tenant_id)
        self._umbral_repo = UmbralMateriaRepository(session, tenant_id)

    # ------------------------------------------------------------------ #
    # Preview (sin persistir)
    # ------------------------------------------------------------------ #

    async def preview(self, file_bytes: bytes, filename: str) -> dict:
        actividades, filas, warnings = parse_calificacion_file(file_bytes, filename)
        return {
            "actividades": actividades,
            "warnings": warnings,
            "preview": filas[:10],
        }

    # ------------------------------------------------------------------ #
    # Cargar calificaciones
    # ------------------------------------------------------------------ #

    async def cargar(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
        file_bytes: bytes,
        filename: str,
        actividades_seleccionadas: list[str],
        actor_id: uuid.UUID,
    ) -> int:
        actividades_meta, filas, _ = parse_calificacion_file(file_bytes, filename)

        actividades_tipo = {a["nombre"]: a["tipo"] for a in actividades_meta}
        seleccionadas = set(actividades_seleccionadas)

        umbral = await self._umbral_repo.get_by_asignacion(asignacion_id)
        umbral_pct = umbral.umbral_pct if umbral else _DEFAULT_UMBRAL_PCT
        valores_aprobatorios = umbral.valores_aprobatorios if umbral else list(_DEFAULT_VALORES_APROBATORIOS)

        now = datetime.now(timezone.utc)
        calificaciones: list[Calificacion] = []

        for fila in filas:
            email = fila["email"]
            lookup_hash = _email_hash(email)
            ep = await self._ep_repo.get_by_hash_for_materia(lookup_hash, materia_id)
            entrada_padron_id = ep.id if ep else None

            for nombre_act in seleccionadas:
                valor = fila.get(nombre_act, "").strip()
                if not valor:
                    continue
                tipo = actividades_tipo.get(nombre_act, "textual")
                nota_num, nota_txt = _parse_valor(valor, tipo)
                aprobado = _derive_aprobado(nota_num, nota_txt, umbral_pct, valores_aprobatorios)

                calificaciones.append(
                    Calificacion(
                        tenant_id=self._tenant_id,
                        entrada_padron_id=entrada_padron_id,
                        materia_id=materia_id,
                        asignacion_id=asignacion_id,
                        actividad=nombre_act,
                        nota_numerica=nota_num,
                        nota_textual=nota_txt,
                        aprobado=aprobado,
                        origen=OrigenCalificacion.importado,
                        importado_at=now,
                    )
                )

        await self._cal_repo.save_all(calificaciones)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="CALIFICACIONES_IMPORTAR",
            detalle={
                "materia_id": str(materia_id),
                "asignacion_id": str(asignacion_id),
                "actividades": list(seleccionadas),
                "count": len(calificaciones),
            },
        )
        return len(calificaciones)

    # ------------------------------------------------------------------ #
    # Importar reporte de finalización (F1.2) — sin persistir calificaciones
    # ------------------------------------------------------------------ #

    async def importar_finalizacion(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
        file_bytes: bytes,
        filename: str,
    ) -> list[dict]:
        """Retorna alumnos con actividades finalizadas pero sin nota registrada."""
        _, filas, _ = parse_calificacion_file(file_bytes, filename)

        calificaciones_existentes = await self._cal_repo.list_by_materia_asignacion(
            materia_id, asignacion_id
        )
        calificadas: set[tuple[str, str]] = {
            (str(c.entrada_padron_id), c.actividad)
            for c in calificaciones_existentes
            if c.entrada_padron_id is not None
        }

        pendientes: list[dict] = []
        for fila in filas:
            email = fila["email"]
            lookup_hash = _email_hash(email)
            ep = await self._ep_repo.get_by_hash_for_materia(lookup_hash, materia_id)
            ep_id = str(ep.id) if ep else None

            for actividad, valor in fila.items():
                if actividad == "email" or not valor.strip():
                    continue
                valor_norm = valor.strip().lower()
                if valor_norm in ("completado", "finalizado", "true", "1", "si", "sí", "yes"):
                    if ep_id is None or (ep_id, actividad) not in calificadas:
                        pendientes.append({"alumno_email": email, "actividad": actividad})

        return pendientes

    # ------------------------------------------------------------------ #
    # Listar
    # ------------------------------------------------------------------ #

    async def listar(
        self,
        materia_id: uuid.UUID,
        asignacion_id: uuid.UUID,
    ) -> list[Calificacion]:
        return await self._cal_repo.list_by_materia_asignacion(materia_id, asignacion_id)


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _derive_aprobado(
    nota_numerica: float | None,
    nota_textual: str | None,
    umbral_pct: int,
    valores_aprobatorios: list[str],
) -> bool:
    if nota_numerica is not None:
        return nota_numerica >= umbral_pct
    if nota_textual is not None:
        return nota_textual.strip() in valores_aprobatorios
    return False


def _parse_valor(valor: str, tipo: str) -> tuple[float | None, str | None]:
    if tipo == "numerica":
        try:
            return float(valor.replace(",", ".")), None
        except ValueError:
            return None, valor
    return None, valor


def _email_hash(email: str) -> str:
    from app.core.security import compute_email_lookup_hash
    return compute_email_lookup_hash(email.lower().strip())
