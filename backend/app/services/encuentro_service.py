"""
app/services/encuentro_service.py — Servicio de encuentros (C-13).

Task 5.1:
  - crear_slot_recurrente: crea SlotEncuentro + N instancias semanales
  - crear_slot_unico: crea slot + 1 instancia
  - editar_instancia: valida regla video_url y persiste cambios
  - generar_html: fragmento HTML con instancias no canceladas
  - listar_slots: slots del usuario autenticado por asignacion_id
  - listar_instancias_slot: instancias del slot, con gate de tenant
  - listar_admin: todas las instancias del tenant con filtros

Decisiones:
  D1: generación síncrona en la misma transacción
  D2: SlotEncuentro/InstanciaEncuentro separados
  D3: HTML generado server-side con f-strings

Nota de implementación:
  Los métodos de creación retornan tuplas de ORM objects (no Pydantic schemas).
  El router es responsable de hacer session.refresh() y serializar.
  Los métodos de listado/edición retornan Pydantic schemas porque los objetos
  vienen de la DB y ya tienen server_defaults populados.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.repositories.encuentro_repo import EncuentroRepository
from app.schemas.encuentro import (
    InstanciaEncuentroResponse,
    InstanciaEncuentroUpdate,
    SlotEncuentroCreate,
    SlotEncuentroResponse,
)
from app.models.encuentros import EstadoInstancia, InstanciaEncuentro, SlotEncuentro


class EncuentroService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = EncuentroRepository(session, tenant_id)

    # ------------------------------------------------------------------
    # Crear slot (D1 — síncrono, misma transacción)
    # ------------------------------------------------------------------

    async def crear_slot_recurrente(
        self,
        data: SlotEncuentroCreate,
        actor_id: uuid.UUID,
    ) -> tuple[SlotEncuentro, list[InstanciaEncuentro]]:
        """Crea un SlotEncuentro recurrente y genera N instancias semanales (RN-13).

        cant_semanas ∈ [1, 52]. Todas las instancias quedan en estado Programado.
        La generación ocurre en la misma transacción del caller.

        Retorna ORM objects (sin server_defaults populados). El caller debe hacer
        session.commit() + session.refresh() antes de serializar.
        """
        slot = SlotEncuentro(
            asignacion_id=data.asignacion_id,
            tipo=data.tipo,
            modalidad=data.modalidad,
            cant_semanas=data.cant_semanas,
            fecha_inicio=data.fecha_inicio,
            fecha_unica=None,
            duracion_minutos=data.duracion_minutos,
            titulo=data.titulo,
            meet_url=data.meet_url,
        )
        slot = await self._repo.create_slot(slot)

        # Generar instancias semanales a partir de fecha_inicio
        instancias_data: list[InstanciaEncuentro] = []
        for i in range(data.cant_semanas):
            fecha = datetime(
                data.fecha_inicio.year,
                data.fecha_inicio.month,
                data.fecha_inicio.day,
                tzinfo=UTC,
            ) + timedelta(weeks=i)
            inst = InstanciaEncuentro(
                slot_id=slot.id,
                fecha_hora=fecha,
                estado=EstadoInstancia.programado,
            )
            instancias_data.append(inst)

        instancias = await self._repo.create_instancias_bulk(instancias_data)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="ENCUENTRO_SLOT_CREAR",
            detalle={
                "slot_id": str(slot.id),
                "cant_instancias": len(instancias),
                "tipo": "recurrente",
            },
        )

        return slot, instancias

    async def crear_slot_unico(
        self,
        data: SlotEncuentroCreate,
        actor_id: uuid.UUID,
    ) -> tuple[SlotEncuentro, list[InstanciaEncuentro]]:
        """Crea un SlotEncuentro único (cant_semanas=0) y exactamente 1 instancia.

        Retorna ORM objects. El caller debe hacer session.commit() + refresh().
        """
        slot = SlotEncuentro(
            asignacion_id=data.asignacion_id,
            tipo=data.tipo,
            modalidad=data.modalidad,
            cant_semanas=0,
            fecha_inicio=None,
            fecha_unica=data.fecha_unica,
            duracion_minutos=data.duracion_minutos,
            titulo=data.titulo,
            meet_url=data.meet_url,
        )
        slot = await self._repo.create_slot(slot)

        fecha = datetime(
            data.fecha_unica.year,
            data.fecha_unica.month,
            data.fecha_unica.day,
            tzinfo=UTC,
        )
        inst = InstanciaEncuentro(
            slot_id=slot.id,
            fecha_hora=fecha,
            estado=EstadoInstancia.programado,
        )
        instancias = await self._repo.create_instancias_bulk([inst])

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="ENCUENTRO_SLOT_CREAR",
            detalle={"slot_id": str(slot.id), "cant_instancias": 1, "tipo": "unico"},
        )

        return slot, instancias

    # ------------------------------------------------------------------
    # Editar instancia
    # ------------------------------------------------------------------

    async def editar_instancia(
        self,
        instancia_id: uuid.UUID,
        data: InstanciaEncuentroUpdate,
        actor_id: uuid.UUID,
    ) -> InstanciaEncuentro:
        """Actualiza los campos editables de una InstanciaEncuentro.

        Regla de negocio: video_url solo cuando estado=Realizado.
        Aislamiento de tenant: si la instancia no existe en el tenant → 404.

        Retorna ORM object. El caller debe hacer commit() + refresh().
        """
        instancia = await self._repo.get_instancia_by_id(instancia_id)
        if instancia is None:
            raise HTTPException(status_code=404, detail="Instancia no encontrada")

        # video_url solo con estado Realizado (puede venir el estado en el update
        # o ya estar en la instancia)
        nuevo_estado = data.estado if data.estado is not None else instancia.estado
        if data.video_url is not None and nuevo_estado != EstadoInstancia.realizado:
            raise HTTPException(
                status_code=422,
                detail="video_url solo puede establecerse cuando estado=Realizado",
            )

        instancia = await self._repo.update_instancia(
            instancia,
            estado=data.estado,
            meet_url=data.meet_url,
            video_url=data.video_url,
            comentario=data.comentario,
        )

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="ENCUENTRO_INSTANCIA_EDITAR",
            detalle={
                "instancia_id": str(instancia_id),
                "nuevo_estado": nuevo_estado.value if nuevo_estado else None,
            },
        )

        return instancia

    # ------------------------------------------------------------------
    # Listar
    # ------------------------------------------------------------------

    async def listar_slots(
        self, asignacion_id: uuid.UUID
    ) -> list[SlotEncuentroResponse]:
        """Retorna los slots del usuario autenticado (por su asignacion_id)."""
        slots = await self._repo.get_slots_by_asignacion(asignacion_id)
        return [SlotEncuentroResponse.model_validate(s) for s in slots]

    async def listar_instancias_slot(
        self, slot_id: uuid.UUID, asignacion_id: uuid.UUID
    ) -> list[InstanciaEncuentroResponse]:
        """Retorna las instancias de un slot si pertenece al asignacion_id dado.

        Si el slot existe pero pertenece a otro docente → 404 (sin revelar existencia).
        """
        slot = await self._repo.get_slot_by_id(slot_id)
        if slot is None or slot.asignacion_id != asignacion_id:
            raise HTTPException(status_code=404, detail="Slot no encontrado")

        instancias = await self._repo.get_instancias_by_slot(slot_id)
        return [InstanciaEncuentroResponse.model_validate(i) for i in instancias]

    async def listar_admin(
        self,
        *,
        materia_id: uuid.UUID | None = None,
        estado: EstadoInstancia | None = None,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        asignacion_id: uuid.UUID | None = None,
    ) -> list[InstanciaEncuentroResponse]:
        """Vista admin: todas las instancias del tenant con filtros opcionales."""
        instancias = await self._repo.get_all_instancias_admin(
            materia_id=materia_id,
            estado=estado,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            asignacion_id=asignacion_id,
        )
        return [InstanciaEncuentroResponse.model_validate(i) for i in instancias]

    # ------------------------------------------------------------------
    # Generar HTML (D3 — server-side con f-strings)
    # ------------------------------------------------------------------

    async def generar_html(self, asignacion_id: uuid.UUID) -> str:
        """Genera un fragmento HTML con las instancias no canceladas del asignacion_id.

        Ordenadas por fecha ascendente. Content-type text/html — listo para copiar
        al aula virtual del LMS.
        """
        instancias = await self._repo.get_all_instancias_admin(
            asignacion_id=asignacion_id,
        )
        # Filtrar canceladas y ordenar (ya vienen ordenadas por fecha asc del repo)
        activas = [i for i in instancias if i.estado != EstadoInstancia.cancelado]

        if not activas:
            return (
                "<div class='encuentros-lista'>"
                "<p>No hay encuentros programados.</p>"
                "</div>"
            )

        filas = []
        for inst in activas:
            grabacion = (
                f" | <a href='{inst.video_url}' target='_blank'>Ver grabación</a>"
                if inst.video_url
                else ""
            )
            meet = (
                f" | <a href='{inst.meet_url}' target='_blank'>Ingresar al encuentro</a>"
                if inst.meet_url
                else ""
            )
            fecha_str = inst.fecha_hora.strftime("%d/%m/%Y %H:%M")
            comentario_html = (
                f"<br><small>{inst.comentario}</small>" if inst.comentario else ""
            )
            filas.append(
                f"<li><strong>{fecha_str}</strong> — {inst.estado.value}"
                f"{meet}{grabacion}{comentario_html}</li>"
            )

        filas_html = "\n".join(filas)
        return (
            f"<div class='encuentros-lista'>"
            f"<ul>\n{filas_html}\n</ul>"
            f"</div>"
        )
