"""app/services/asignacion_service.py — Servicio CRUD de Asignacion (C-07)."""
from __future__ import annotations

import uuid
from datetime import date

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession


def _audit_value(v: object) -> object:
    """Convierte valores no serializables a JSON (ej. date → ISO string)."""
    if isinstance(v, date):
        return v.isoformat()
    return v

from app.core.audit import audit
from app.models.asignacion import Asignacion
from app.repositories.asignacion_repo import AsignacionRepository
from app.repositories.rol_repo import RolRepository
from app.repositories.usuario_repo import UsuarioRepository
from app.schemas.asignacion import AsignacionConNombres, AsignacionCreate, AsignacionUpdate


class AsignacionService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._repo = AsignacionRepository(session, tenant_id)

    async def crear(self, body: AsignacionCreate, actor_id: uuid.UUID) -> Asignacion:
        if body.usuario_id is not None:
            usuario_repo = UsuarioRepository(self._session, self._tenant_id)
            if await usuario_repo.get_by_id(body.usuario_id) is None:
                raise HTTPException(status_code=404, detail="Usuario no encontrado")

        if body.rol_id is not None:
            rol_repo = RolRepository(self._session, self._tenant_id)
            if await rol_repo.get_by_id(body.rol_id) is None:
                raise HTTPException(status_code=404, detail="Rol no encontrado")

        asignacion = Asignacion(
            usuario_id=body.usuario_id,
            rol_id=body.rol_id,
            desde=body.desde,
            hasta=body.hasta,
            materia_id=body.materia_id,
            carrera_id=body.carrera_id,
            cohorte_id=body.cohorte_id,
            comisiones=body.comisiones,
            responsable_id=body.responsable_id,
        )
        await self._repo.add(asignacion)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="ASIGNACION_CREAR",
            detalle={
                "usuario_id": str(body.usuario_id) if body.usuario_id else None,
                "rol_id": str(body.rol_id) if body.rol_id else None,
                "desde": str(body.desde),
            },
        )
        return asignacion

    async def obtener(self, asignacion_id: uuid.UUID) -> Asignacion:
        a = await self._repo.get_by_id(asignacion_id)
        if a is None:
            raise HTTPException(status_code=404, detail="Asignacion no encontrada")
        return a

    async def listar(
        self,
        rol_id: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        vigentes_only: bool = False,
    ) -> list[Asignacion]:
        return await self._repo.list_by_filtro(
            rol_id=rol_id,
            materia_id=materia_id,
            vigentes_only=vigentes_only,
        )

    async def listar_con_nombres(
        self,
        rol_id: uuid.UUID | None = None,
        materia_id: uuid.UUID | None = None,
        carrera_id: uuid.UUID | None = None,
        usuario_id: uuid.UUID | None = None,
        vigentes_only: bool = False,
    ) -> list[AsignacionConNombres]:
        rows = await self._repo.list_con_nombres(
            rol_id=rol_id,
            materia_id=materia_id,
            carrera_id=carrera_id,
            usuario_id=usuario_id,
            vigentes_only=vigentes_only,
        )
        result = []
        for row in rows:
            a = row.asignacion
            result.append(
                AsignacionConNombres(
                    id=a.id,
                    tenant_id=a.tenant_id,
                    usuario_id=a.usuario_id,
                    usuario_nombre=row.usuario_nombre or "",
                    usuario_apellidos=row.usuario_apellidos or "",
                    rol_id=a.rol_id,
                    rol_nombre=row.rol_nombre,
                    desde=a.desde,
                    hasta=a.hasta,
                    materia_id=a.materia_id,
                    materia_nombre=row.materia_nombre,
                    carrera_id=a.carrera_id,
                    cohorte_id=a.cohorte_id,
                    comisiones=a.comisiones,
                    responsable_id=a.responsable_id,
                    estado_vigencia=a.estado_vigencia,
                    created_at=a.created_at,
                    updated_at=a.updated_at,
                )
            )
        return result

    async def actualizar(
        self, asignacion_id: uuid.UUID, body: AsignacionUpdate, actor_id: uuid.UUID
    ) -> Asignacion:
        asignacion = await self.obtener(asignacion_id)
        cambios = body.model_dump(exclude_none=True)
        await self._repo.update(asignacion, cambios)
        await self._session.flush()

        await audit(
            self._session,
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="ASIGNACION_MODIFICAR",
            detalle={"asignacion_id": str(asignacion_id), **{k: _audit_value(v) for k, v in cambios.items()}},
        )
        return asignacion
