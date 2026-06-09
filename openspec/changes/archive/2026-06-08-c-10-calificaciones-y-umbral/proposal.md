## Why

Con el padrón de alumnos ya versionado (C-09), el sistema necesita incorporar las calificaciones reales del LMS para poder detectar atrasos, rankear actividades y generar reportes. Sin calificaciones importadas y sin umbral configurado, el PROFESOR no puede usar ninguna funcionalidad de análisis del sistema.

## What Changes

- Nuevo modelo `Calificacion`: almacena nota numérica o textual por alumno/actividad, con campo derivado `aprobado` calculado contra el umbral de la materia.
- Nuevo modelo `UmbralMateria`: permite al PROFESOR configurar el porcentaje mínimo aprobatorio (default 60%) y el conjunto de valores textuales aprobatorios, con scope por asignación.
- Endpoint de importación de calificaciones desde archivo LMS (xlsx/csv): detecta columnas de actividades, muestra vista previa, permite selección de actividades a incluir.
- Endpoint de importación de reporte de finalización (F1.2): detecta TPs entregados sin nota.
- Endpoint de configuración de umbral por materia (F2.1).
- Migración Alembic: tablas `calificacion` y `umbral_materia`.
- Audit `CALIFICACIONES_IMPORTAR` en toda operación de importación.

## Capabilities

### New Capabilities

- `calificaciones`: Gestión de calificaciones por alumno y actividad — modelos, importación desde LMS, campo `aprobado` derivado, audit.
- `umbral-materia`: Configuración del umbral de aprobación por materia y asignación — modelo, CRUD, valores textuales aprobatorios.

### Modified Capabilities

_(ninguna — no se modifican specs existentes)_

## Impact

- **Nuevos modelos**: `Calificacion`, `UmbralMateria` — nuevas tablas en PostgreSQL.
- **Nuevos endpoints**: `POST /api/v1/calificaciones/importar`, `GET /api/v1/calificaciones/preview`, `POST /api/v1/umbral`, `GET /api/v1/umbral`, `PUT /api/v1/umbral`.
- **Dependencias existentes**: `EntradaPadron` (FK desde `Calificacion`), `Asignacion` (FK desde `UmbralMateria`), `Materia`.
- **Nuevas dependencias de librería**: ninguna — openpyxl y httpx ya están instalados (C-09).
- **Migración Alembic**: 0006 — `calificacion` + `umbral_materia`.
- **No hay breaking changes**: ningún endpoint existente se modifica.
