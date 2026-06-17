"""app/services/equipo_service.py — Operaciones de alto nivel sobre equipos docentes (C-08).

Operaciones sobre grupos de Asignacion:
  - mis_asignaciones: asignaciones del usuario autenticado
  - listar: todas las asignaciones del tenant con filtros
  - asignar_masiva: crear N asignaciones atómicamente (F4.4, RN-30)
  - clonar: duplicar equipo entre cohortes (F4.5, RN-12)
  - modificar_vigencia: actualizar desde/hasta en bloque (F4.6)
  - exportar_csv: generador CSV en streaming (F4.7)
"""
from __future__ import annotations

import csv
import io
import uuid
from collections.abc import AsyncGenerator
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models.asignacion import Asignacion
from app.models.carrera import Carrera
from app.models.cohorte import Cohorte
from app.models.materia import Materia
from app.models.rol import Rol
from app.models.usuario import Usuario
from app.repositories.asignacion_repo import AsignacionRepository
from app.repositories.carrera_repo import CarreraRepository
from app.repositories.cohorte_repo import CohorteRepository
from app.repositories.materia_repo import MateriaRepository
from app.repositories.usuario_repo import UsuarioRepository
from app.schemas.equipo import (
    EquipoAsignacionMasivaInput,
    EquipoClonarInput,
    EquipoVigenciaInput,
)


class EquipoService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = AsignacionRepository(session, tenant_id)
        self._usuario_repo = UsuarioRepository(session, tenant_id)

    # ------------------------------------------------------------------ #
    # Lectura
    # ------------------------------------------------------------------ #

    async def mis_asignaciones(
        self,
        usuario_id: uuid.UUID,
        vigentes_only: bool = False,
        materia_id: uuid.UUID | None = None,
        rol_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
    ) -> list[Asignacion]:
        return await self._repo.list_by_filtro(
            rol_id=rol_id,
            materia_id=materia_id,
            carrera_id=carrera_id,
            cohorte_id=cohorte_id,
            vigentes_only=vigentes_only,
        ) if rol_id or materia_id or carrera_id or cohorte_id or vigentes_only else (
            await self._repo.list_by_usuario(usuario_id)
        )

    async def listar(
        self,
        rol_id: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
        usuario_id: uuid.UUID | None = None,
        vigentes_only: bool = False,
    ) -> list[Asignacion]:
        if usuario_id is not None:
            return await self._repo.list_by_usuario(usuario_id)
        return await self._repo.list_by_filtro(
            rol_id=rol_id,
            materia_id=materia_id,
            carrera_id=carrera_id,
            cohorte_id=cohorte_id,
            vigentes_only=vigentes_only,
        )

    # ------------------------------------------------------------------ #
    # Asignación masiva (F4.4)
    # ------------------------------------------------------------------ #

    async def asignar_masiva(
        self, body: EquipoAsignacionMasivaInput, actor_id: uuid.UUID
    ) -> list[Asignacion]:
        existing_ids = await self._usuario_repo.get_existing_ids(body.usuario_ids)
        missing = [uid for uid in body.usuario_ids if uid not in existing_ids]
        if missing:
            raise HTTPException(
                status_code=404,
                detail=f"Usuarios no encontrados en este tenant: {[str(m) for m in missing]}",
            )

        asignaciones = [
            Asignacion(
                tenant_id=self._tenant_id,
                usuario_id=uid,
                rol_id=body.rol_id,
                materia_id=body.materia_id,
                carrera_id=body.carrera_id,
                cohorte_id=body.cohorte_id,
                comisiones=body.comisiones,
                responsable_id=body.responsable_id,
                desde=body.desde,
                hasta=body.hasta,
            )
            for uid in body.usuario_ids
        ]
        self._session.add_all(asignaciones)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="EQUIPO_ASIGNACION_MASIVA",
            detalle={
                "usuario_ids": [str(uid) for uid in body.usuario_ids],
                "rol_id": str(body.rol_id),
                "count": len(asignaciones),
            },
        )
        return asignaciones

    # ------------------------------------------------------------------ #
    # Clonar equipo entre cohortes (F4.5 / RN-12)
    # ------------------------------------------------------------------ #

    async def clonar(
        self, body: EquipoClonarInput, actor_id: uuid.UUID
    ) -> list[Asignacion]:
        await self._validar_contexto_existe(
            body.materia_id_destino, body.carrera_id_destino, body.cohorte_id_destino
        )

        vigentes_origen = await self._repo.list_by_filtro(
            materia_id=body.materia_id_origen,
            carrera_id=body.carrera_id_origen,
            cohorte_id=body.cohorte_id_origen,
            vigentes_only=True,
        )

        if not vigentes_origen:
            return []

        clonadas = [
            Asignacion(
                tenant_id=self._tenant_id,
                usuario_id=a.usuario_id,
                rol_id=a.rol_id,
                materia_id=body.materia_id_destino,
                carrera_id=body.carrera_id_destino,
                cohorte_id=body.cohorte_id_destino,
                comisiones=list(a.comisiones),
                responsable_id=a.responsable_id,
                desde=body.desde_nuevo,
                hasta=body.hasta_nuevo,
            )
            for a in vigentes_origen
        ]
        self._session.add_all(clonadas)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="EQUIPO_CLONAR",
            detalle={
                "origen": {
                    "materia_id": str(body.materia_id_origen),
                    "carrera_id": str(body.carrera_id_origen),
                    "cohorte_id": str(body.cohorte_id_origen),
                },
                "destino": {
                    "materia_id": str(body.materia_id_destino),
                    "carrera_id": str(body.carrera_id_destino),
                    "cohorte_id": str(body.cohorte_id_destino),
                },
                "count": len(clonadas),
            },
        )
        return clonadas

    # ------------------------------------------------------------------ #
    # Modificar vigencia en bloque (F4.6)
    # ------------------------------------------------------------------ #

    async def modificar_vigencia(
        self, body: EquipoVigenciaInput, actor_id: uuid.UUID
    ) -> dict:
        values: dict = {}
        if body.desde is not None:
            values["desde"] = body.desde
        if body.hasta is not None:
            values["hasta"] = body.hasta

        if not values:
            return {"actualizadas": 0}

        stmt = (
            update(Asignacion)
            .where(
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.materia_id == body.materia_id,
                Asignacion.carrera_id == body.carrera_id,
                Asignacion.cohorte_id == body.cohorte_id,
                Asignacion.deleted_at.is_(None),
            )
            .values(**values)
        )
        result = await self._session.execute(stmt)
        rowcount = result.rowcount

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="EQUIPO_VIGENCIA_MODIFICAR",
            detalle={
                "actualizadas": rowcount,
                "materia_id": str(body.materia_id),
                "cohorte_id": str(body.cohorte_id),
                **{k: v.isoformat() for k, v in values.items()},
            },
        )
        return {"actualizadas": rowcount}

    # ------------------------------------------------------------------ #
    # Exportar a CSV en streaming (F4.7)
    # ------------------------------------------------------------------ #

    async def exportar_csv(
        self,
        materia_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        cohorte_id: uuid.UUID | None = None,
    ) -> AsyncGenerator[str, None]:
        stmt = (
            select(
                Asignacion.id,
                Usuario.email,
                Usuario.nombre,
                Usuario.apellidos,
                Rol.nombre.label("rol_nombre"),
                Materia.nombre.label("materia_nombre"),
                Carrera.nombre.label("carrera_nombre"),
                Cohorte.nombre.label("cohorte_nombre"),
                Asignacion.comisiones,
                Asignacion.desde,
                Asignacion.hasta,
            )
            .join(Usuario, Usuario.id == Asignacion.usuario_id)
            .join(Rol, Rol.id == Asignacion.rol_id)
            .outerjoin(Materia, Materia.id == Asignacion.materia_id)
            .outerjoin(Carrera, Carrera.id == Asignacion.carrera_id)
            .outerjoin(Cohorte, Cohorte.id == Asignacion.cohorte_id)
            .where(
                Asignacion.tenant_id == self._tenant_id,
                Asignacion.deleted_at.is_(None),
            )
        )
        if materia_id is not None:
            stmt = stmt.where(Asignacion.materia_id == materia_id)
        if carrera_id is not None:
            stmt = stmt.where(Asignacion.carrera_id == carrera_id)
        if cohorte_id is not None:
            stmt = stmt.where(Asignacion.cohorte_id == cohorte_id)

        result = await self._session.execute(stmt)
        rows = result.fetchall()

        return _csv_generator(rows)

    # ------------------------------------------------------------------ #
    # Helpers privados
    # ------------------------------------------------------------------ #

    async def _validar_contexto_existe(
        self,
        materia_id: uuid.UUID,
        carrera_id: uuid.UUID,
        cohorte_id: uuid.UUID,
    ) -> None:
        # Use tenant-scoped repositories — no post-facto tenant_id check needed.
        # The repo returns None for any entity that does not belong to this tenant.
        mat = await MateriaRepository(self._session, self._tenant_id).get_by_id(materia_id)
        if mat is None:
            raise HTTPException(status_code=404, detail="Materia destino no encontrada")
        carr = await CarreraRepository(self._session, self._tenant_id).get_by_id(carrera_id)
        if carr is None:
            raise HTTPException(status_code=404, detail="Carrera destino no encontrada")
        coh = await CohorteRepository(self._session, self._tenant_id).get_by_id(cohorte_id)
        if coh is None:
            raise HTTPException(status_code=404, detail="Cohorte destino no encontrada")


def _csv_generator(rows):
    """Generador sincrónico de líneas CSV para StreamingResponse."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow([
        "asignacion_id", "usuario_email", "usuario_nombre", "usuario_apellidos",
        "rol", "materia", "carrera", "cohorte", "comisiones",
        "desde", "hasta", "estado_vigencia",
    ])
    yield buf.getvalue()

    hoy = date.today()
    for row in rows:
        buf = io.StringIO()
        writer = csv.writer(buf)
        hasta = row.hasta
        if hasta is None:
            estado = "Vigente"
        elif hasta < hoy:
            estado = "Vencida"
        else:
            estado = "Vigente"
        writer.writerow([
            str(row.id),
            row.email or "",
            row.nombre or "",
            row.apellidos or "",
            row.rol_nombre or "",
            row.materia_nombre or "",
            row.carrera_nombre or "",
            row.cohorte_nombre or "",
            ";".join(row.comisiones or []),
            str(row.desde) if row.desde else "",
            str(hasta) if hasta else "",
            estado,
        ])
        yield buf.getvalue()
