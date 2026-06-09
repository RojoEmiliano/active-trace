"""
app/api/v1/routers/coloquios/__init__.py — Router raíz del módulo de coloquios (C-14).

Agrega los sub-routers:
  - convocatorias.py  → gestión de convocatorias (COORDINADOR/ADMIN)
  - reservas.py       → reserva/cancelación de turnos (ALUMNO)
  - resultados.py     → registro y consulta de resultados (COORDINADOR/ADMIN)
"""
from fastapi import APIRouter

from app.api.v1.routers.coloquios.convocatorias import router as convocatorias_router
from app.api.v1.routers.coloquios.reservas import router as reservas_router
from app.api.v1.routers.coloquios.resultados import router as resultados_router

router = APIRouter(prefix="/api/v1/coloquios", tags=["coloquios"])

router.include_router(convocatorias_router)
router.include_router(reservas_router)
router.include_router(resultados_router)
