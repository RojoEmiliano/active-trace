## Why

La cadena Alembic tiene una bifurcación no documentada que rompe deploys en ambiente limpio, y los modelos SQLAlchemy tienen type hints incorrectos (`float` donde debería ser `Decimal`, `object` donde debería ser `date`/`datetime`) que generan discrepancias silenciosas en runtime y dificultan el análisis estático. Adicionalmente, existe naming ambiguo en un archivo de migración (`020_` duplicado) y dead code en un servicio. Estas son correcciones mecánicas que no bloquean ningún change en particular pero sí degradan la calidad del codebase y pueden causar bugs difíciles de rastrear en producción.

## What Changes

- **Documentación Alembic**: aclarar que el comando correcto es `alembic upgrade heads` (plural) en README y/o scripts de setup de contenedor, para evitar fallos en ambiente limpio con bifurcación de cadena.
- **Renombrar migración**: `20260616_0001_020_materia_categoria.py` → `20260616_0001_021_materia_categoria.py` (solo nombre de archivo, sin tocar el `revision` ID interno).
- **`Mapped[float]` → `Mapped[Decimal]`**: en todas las columnas monetarias de `liquidacion.py` (5 columnas), con su import y ajuste de servicios que compensaban manualmente.
- **`Mapped[object]` → tipos concretos de fecha**: `date`, `datetime` en `encuentros.py`, `guardia.py` y `audit_log.py` con los imports necesarios.
- **Eliminar dead code**: bloque `stmt = select(...)` construido pero nunca ejecutado en `liquidacion_service.py:375-382`.

## Capabilities

### New Capabilities

_(ninguna — este change no introduce capacidades nuevas)_

### Modified Capabilities

_(ninguna — los cambios son puramente de tipos/nomenclatura, sin cambio en contratos de API ni en reglas de negocio)_

## Impact

- **`backend/alembic/versions/20260616_0001_020_materia_categoria.py`** — renombrado a `021_materia_categoria.py`
- **`backend/app/models/liquidacion.py`** — columnas monetarias con tipo corregido
- **`backend/app/models/encuentros.py`** — columnas de fecha con tipo corregido
- **`backend/app/models/guardia.py`** — columna de fecha con tipo corregido
- **`backend/app/models/audit_log.py`** — columna de fecha con tipo corregido
- **`backend/app/services/liquidacion_service.py`** — dead code eliminado; posibles ajustes si el servicio usaba `Decimal(str(...))` para compensar el tipo incorrecto
- **`README.md`** y/o `Makefile`/`docker-compose` — documentación del comando `alembic upgrade heads`
- Sin cambios en API pública, schemas Pydantic ni lógica de negocio
