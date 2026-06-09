"""
app/services/comunicacion_service.py — Servicio de comunicaciones salientes (C-12).

Implementa:
  - RN-16: preview obligatorio antes de encolar
  - RN-15: máquina de estados (Pendiente→Enviando→Enviado/Fallido, Pendiente→Cancelado)
  - RN-17: aprobación por lote o individual antes del despacho

Variables de plantilla permitidas: {{nombre_alumno}}, {{materia}}, {{comision}}.
Renderizado lazy (al vuelo, no almacenado).
"""
from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comunicacion import Comunicacion, ComunicacionEstado, transicion_es_valida
from app.models.entrada_padron import EntradaPadron
from app.models.materia import Materia
from app.repositories.comunicacion_repo import ComunicacionRepository
from app.schemas.comunicacion import (
    ComunicacionResponseSchema,
    PanelFiltrosSchema,
    PreviewItemSchema,
    PreviewResponseSchema,
)

_VAR_PATTERN = re.compile(r"\{\{(\w+)\}\}")
_VARIABLES_PERMITIDAS = {"nombre_alumno", "materia", "comision"}

MAX_RETRIES = 3


class InvalidStateTransitionError(Exception):
    def __init__(self, desde: ComunicacionEstado, hacia: ComunicacionEstado) -> None:
        super().__init__(f"Transición inválida: {desde.value} → {hacia.value}")
        self.desde = desde
        self.hacia = hacia


class ComunicacionService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = ComunicacionRepository(session, tenant_id)

    # ------------------------------------------------------------------
    # Preview (RN-16 — obligatorio antes de encolar)
    # ------------------------------------------------------------------

    async def generar_preview(
        self,
        plantilla_asunto: str,
        plantilla_cuerpo: str,
        alumno_ids: list[uuid.UUID],
        materia_id: uuid.UUID,
    ) -> PreviewResponseSchema:
        """Renderiza la plantilla por alumno sin persistir nada.

        Valida que las variables usadas estén en la whitelist antes de cargar datos.
        """
        self._validar_variables(plantilla_asunto)
        self._validar_variables(plantilla_cuerpo)

        materia = await self._get_materia(materia_id)
        entradas = await self._get_entradas(alumno_ids)

        items: list[PreviewItemSchema] = []
        for entrada in entradas:
            vars_ctx = {
                "nombre_alumno": f"{entrada.nombre} {entrada.apellidos}",
                "materia": materia.nombre,
                "comision": entrada.comision or "",
            }
            items.append(PreviewItemSchema(
                alumno_id=entrada.id,
                nombre_alumno=vars_ctx["nombre_alumno"],
                asunto_renderizado=_render(plantilla_asunto, vars_ctx),
                cuerpo_renderizado=_render(plantilla_cuerpo, vars_ctx),
            ))

        return PreviewResponseSchema(items=items, total=len(items))

    # ------------------------------------------------------------------
    # Encolar lote (F3.2 / RN-15 — estado inicial: Pendiente)
    # ------------------------------------------------------------------

    async def encolar_lote(
        self,
        enviado_por_id: uuid.UUID,
        materia_id: uuid.UUID,
        alumno_ids: list[uuid.UUID],
        plantilla_asunto: str,
        plantilla_cuerpo: str,
    ) -> uuid.UUID:
        """Crea N Comunicacion en estado Pendiente bajo el mismo lote_id."""
        self._validar_variables(plantilla_asunto)
        self._validar_variables(plantilla_cuerpo)

        materia = await self._get_materia(materia_id)
        entradas = await self._get_entradas(alumno_ids)

        lote_id = uuid.uuid4()
        mensajes: list[dict] = []
        for entrada in entradas:
            vars_ctx = {
                "nombre_alumno": f"{entrada.nombre} {entrada.apellidos}",
                "materia": materia.nombre,
                "comision": entrada.comision or "",
            }
            mensajes.append({
                "destinatario": entrada.email,
                "asunto": _render(plantilla_asunto, vars_ctx),
                "cuerpo": _render(plantilla_cuerpo, vars_ctx),
            })

        await self._repo.create_lote(
            tenant_id=self._tenant_id,
            enviado_por_id=enviado_por_id,
            materia_id=materia_id,
            lote_id=lote_id,
            mensajes=mensajes,
        )
        return lote_id

    # ------------------------------------------------------------------
    # Aprobación (F3.3 / RN-17)
    # ------------------------------------------------------------------

    async def aprobar_lote(
        self,
        lote_id: uuid.UUID,
        accion: str,
    ) -> int:
        """Aprueba o cancela todos los Pendiente de un lote.

        Retorna el número de mensajes afectados.
        """
        nuevo_estado = (
            ComunicacionEstado.enviando if accion == "aprobar" else ComunicacionEstado.cancelado
        )
        pendientes = await self._repo.get_pendientes_por_lote(lote_id)
        for c in pendientes:
            self._validar_transicion(c, nuevo_estado)
            await self._repo.update_estado(c, nuevo_estado)
        return len(pendientes)

    async def gestionar_individual(
        self,
        comunicacion_id: uuid.UUID,
        accion: str,
    ) -> Comunicacion:
        """Aprueba o cancela un mensaje individual."""
        c = await self._repo.get_by_id(comunicacion_id)
        if c is None:
            raise HTTPException(status_code=404, detail="Comunicacion no encontrada")

        nuevo_estado = (
            ComunicacionEstado.enviando if accion == "aprobar" else ComunicacionEstado.cancelado
        )
        self._validar_transicion(c, nuevo_estado)
        await self._repo.update_estado(c, nuevo_estado)
        return c

    # ------------------------------------------------------------------
    # Panel de seguimiento
    # ------------------------------------------------------------------

    async def get_panel(
        self,
        filtros: PanelFiltrosSchema,
    ) -> list[ComunicacionResponseSchema]:
        comunicaciones = await self._repo.list_by_filtros(filtros)
        return [ComunicacionResponseSchema.model_validate(c) for c in comunicaciones]

    # ------------------------------------------------------------------
    # Helpers privados
    # ------------------------------------------------------------------

    def _validar_variables(self, texto: str) -> None:
        encontradas = set(_VAR_PATTERN.findall(texto))
        invalidas = encontradas - _VARIABLES_PERMITIDAS
        if invalidas:
            raise HTTPException(
                status_code=422,
                detail=f"Variables no reconocidas en plantilla: {sorted(invalidas)}",
            )

    def _validar_transicion(
        self,
        comunicacion: Comunicacion,
        nuevo_estado: ComunicacionEstado,
    ) -> None:
        if not transicion_es_valida(comunicacion.estado, nuevo_estado):
            raise InvalidStateTransitionError(comunicacion.estado, nuevo_estado)

    async def _get_materia(self, materia_id: uuid.UUID) -> Materia:
        stmt = select(Materia).where(
            Materia.tenant_id == self._tenant_id,
            Materia.id == materia_id,
            Materia.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        materia = result.scalar_one_or_none()
        if materia is None:
            raise HTTPException(status_code=404, detail="Materia no encontrada")
        return materia

    async def _get_entradas(self, alumno_ids: list[uuid.UUID]) -> list[EntradaPadron]:
        stmt = select(EntradaPadron).where(
            EntradaPadron.tenant_id == self._tenant_id,
            EntradaPadron.id.in_(alumno_ids),
            EntradaPadron.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())


def _render(template: str, ctx: dict[str, str]) -> str:
    """Sustituye {{variable}} por el valor correspondiente."""
    return _VAR_PATTERN.sub(lambda m: ctx.get(m.group(1), m.group(0)), template)
