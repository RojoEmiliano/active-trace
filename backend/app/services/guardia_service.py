"""
app/services/guardia_service.py — Servicio de guardias (C-13).

Task 5.2:
  - registrar_guardia: asocia a asignacion_id del usuario autenticado
  - listar_guardias: scope según permiso del usuario
  - exportar_csv: genera CSV con stdlib csv (D4)

Nota: registrar_guardia retorna ORM object. El caller debe refresh().
"""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.repositories.guardia_repo import GuardiaRepository
from app.schemas.guardia import GuardiaCreate, GuardiaListParams, GuardiaResponse
from app.models.guardia import Guardia


class GuardiaService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = GuardiaRepository(session, tenant_id)

    async def registrar_guardia(
        self,
        data: GuardiaCreate,
        asignacion_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> Guardia:
        """Registra una guardia asociada al asignacion_id del usuario autenticado.

        El asignacion_id siempre viene del JWT/servicio de identidad, nunca del body.
        Retorna ORM object. El caller debe hacer commit() + refresh().
        """
        guardia = Guardia(
            asignacion_id=asignacion_id,
            materia_id=data.materia_id,
            carrera_id=data.carrera_id,
            cohorte_id=data.cohorte_id,
            fecha_hora=data.fecha_hora,
            duracion_minutos=data.duracion_minutos,
            notas=data.notas,
        )
        guardia = await self._repo.create_guardia(guardia)

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GUARDIA_REGISTRAR",
            detalle={"guardia_id": str(guardia.id), "asignacion_id": str(asignacion_id)},
        )

        return guardia

    async def listar_guardias(
        self,
        params: GuardiaListParams,
        *,
        scope_asignacion_id: uuid.UUID | None = None,
    ) -> list[GuardiaResponse]:
        """Lista guardias del tenant.

        Para TUTOR: scope_asignacion_id = su asignacion_id (forzado).
        Para COORDINADOR/ADMIN: scope_asignacion_id = None (ve todo el tenant).
        Los filtros adicionales de params se aplican en todos los casos.
        """
        # Si hay scope, sobreescribe el filtro de asignacion_id
        effective_asignacion_id = scope_asignacion_id or params.asignacion_id

        guardias = await self._repo.get_guardias(
            asignacion_id=effective_asignacion_id,
            materia_id=params.materia_id,
            carrera_id=params.carrera_id,
            cohorte_id=params.cohorte_id,
            creada_desde=params.creada_desde,
            creada_hasta=params.creada_hasta,
        )
        return [GuardiaResponse.model_validate(g) for g in guardias]

    async def exportar_csv(
        self,
        params: GuardiaListParams,
    ) -> str:
        """Genera el contenido CSV con todas las guardias del tenant (D4).

        Usa stdlib csv, sin dependencias externas.
        Columnas: id, asignacion_id, materia_id, carrera_id, cohorte_id,
                  fecha_hora, duracion_minutos, notas, created_at
        """
        guardias = await self._repo.get_guardias_export(
            asignacion_id=params.asignacion_id,
            materia_id=params.materia_id,
            carrera_id=params.carrera_id,
            cohorte_id=params.cohorte_id,
            creada_desde=params.creada_desde,
            creada_hasta=params.creada_hasta,
        )

        output = io.StringIO()
        writer = csv.writer(output)

        # Encabezados
        writer.writerow([
            "id",
            "asignacion_id",
            "materia_id",
            "carrera_id",
            "cohorte_id",
            "fecha_hora",
            "duracion_minutos",
            "notas",
            "created_at",
        ])

        for g in guardias:
            writer.writerow([
                str(g.id),
                str(g.asignacion_id),
                str(g.materia_id),
                str(g.carrera_id) if g.carrera_id else "",
                str(g.cohorte_id) if g.cohorte_id else "",
                g.fecha_hora.isoformat() if g.fecha_hora else "",
                g.duracion_minutos,
                g.notas or "",
                g.created_at.isoformat() if g.created_at else "",
            ])

        return output.getvalue()
