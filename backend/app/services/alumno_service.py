"""app/services/alumno_service.py — Panel del alumno: situación académica propia."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calificacion import Calificacion
from app.models.cohorte import Cohorte
from app.models.materia import Materia
from app.repositories.entrada_padron_repo import EntradaPadronRepository
from app.schemas.alumno import CalificacionAlumnoItem, MateriaAlumnoItem, SituacionAlumnoSchema


class AlumnoService:
    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def get_situacion(
        self,
        email_hash: str,
        nombre: str | None,
        apellidos: str | None,
    ) -> SituacionAlumnoSchema:
        ep_repo = EntradaPadronRepository(self._session, self._tenant_id)
        pairs = await ep_repo.list_all_by_hash_with_version(email_hash)

        materias: list[MateriaAlumnoItem] = []
        for ep, vp in pairs:
            materia = await self._session.get(Materia, vp.materia_id)
            cohorte = await self._session.get(Cohorte, vp.cohorte_id)
            if materia is None or cohorte is None:
                continue

            cal_result = await self._session.execute(
                select(Calificacion).where(
                    Calificacion.tenant_id == self._tenant_id,
                    Calificacion.entrada_padron_id == ep.id,
                    Calificacion.deleted_at.is_(None),
                )
            )
            calificaciones_db = list(cal_result.scalars().all())
            calificaciones = [
                CalificacionAlumnoItem(
                    actividad=c.actividad,
                    nota_numerica=float(c.nota_numerica) if c.nota_numerica is not None else None,
                    nota_textual=c.nota_textual,
                    aprobado=c.aprobado,
                )
                for c in calificaciones_db
            ]

            materias.append(
                MateriaAlumnoItem(
                    materia_id=materia.id,
                    materia_nombre=materia.nombre,
                    materia_codigo=materia.codigo,
                    cohorte_id=cohorte.id,
                    cohorte_nombre=cohorte.nombre,
                    cohorte_anio=cohorte.anio,
                    calificaciones=calificaciones,
                    total=len(calificaciones),
                    aprobadas=sum(1 for c in calificaciones if c.aprobado),
                )
            )

        return SituacionAlumnoSchema(
            nombre=nombre,
            apellidos=apellidos,
            materias=materias,
        )
