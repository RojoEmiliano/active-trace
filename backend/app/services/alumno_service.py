"""app/services/alumno_service.py — Panel del alumno: situación académica propia."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calificacion import Calificacion
from app.models.cohorte import Cohorte
from app.models.materia import Materia
from app.models.umbral_materia import UmbralMateria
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

            umbral_pct, estado_atraso = await self._calcular_estado_atraso(
                calificaciones_db, calificaciones
            )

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
                    umbral_pct=umbral_pct,
                    estado_atraso=estado_atraso,
                )
            )

        return SituacionAlumnoSchema(
            nombre=nombre,
            apellidos=apellidos,
            materias=materias,
        )

    async def _calcular_estado_atraso(
        self,
        calificaciones_db: list[Calificacion],
        calificaciones: list[CalificacionAlumnoItem],
    ) -> tuple[int | None, str]:
        """Devuelve (umbral_pct, estado_atraso) usando el umbral real del docente.

        estado_atraso: "al_dia" | "atrasado" | "sin_datos"
        sin_datos → sin calificaciones o sin umbral configurado.
        """
        if not calificaciones_db:
            return None, "sin_datos"

        asignacion_id = calificaciones_db[0].asignacion_id
        umbral_result = await self._session.execute(
            select(UmbralMateria).where(
                UmbralMateria.tenant_id == self._tenant_id,
                UmbralMateria.asignacion_id == asignacion_id,
            )
        )
        umbral = umbral_result.scalar_one_or_none()
        if umbral is None:
            return None, "sin_datos"

        total = len(calificaciones)
        if total == 0:
            return umbral.umbral_pct, "sin_datos"

        aprobadas = sum(1 for c in calificaciones if c.aprobado)
        pct_alumno = (aprobadas / total) * 100
        estado = "al_dia" if pct_alumno >= umbral.umbral_pct else "atrasado"
        return umbral.umbral_pct, estado
