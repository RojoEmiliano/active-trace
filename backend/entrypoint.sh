#!/bin/sh
# backend/entrypoint.sh
# Corre las migraciones Alembic y luego levanta Uvicorn.
# Se ejecuta como entrypoint del servicio api en producción.

set -e

echo "[entrypoint] Corriendo migraciones Alembic..."
alembic -c alembic/alembic.ini upgrade heads

echo "[entrypoint] Migraciones aplicadas. Iniciando API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
