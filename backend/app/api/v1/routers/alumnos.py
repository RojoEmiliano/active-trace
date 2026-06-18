"""
app/api/v1/routers/alumnos.py — Panel del alumno.

Endpoints:
  GET /api/v1/alumnos/me/situacion → SituacionAlumnoSchema (200)
    Devuelve las materias y calificaciones del usuario autenticado,
    buscando por su email_lookup_hash en la tabla entrada_padron.
    No requiere permiso especial: el alumno solo ve sus propios datos.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.usuario import Usuario
from app.schemas.alumno import SituacionAlumnoSchema
from app.services.alumno_service import AlumnoService

router = APIRouter(prefix="/api/v1/alumnos", tags=["alumnos"])


@router.get("/me/situacion", response_model=SituacionAlumnoSchema, status_code=status.HTTP_200_OK)
async def mi_situacion_academica(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> SituacionAlumnoSchema:
    """Devuelve materias y calificaciones del alumno autenticado."""
    service = AlumnoService(session, current_user.tenant_id)
    return await service.get_situacion(
        email_hash=current_user.email_lookup_hash,
        nombre=current_user.nombre,
        apellidos=current_user.apellidos,
    )
