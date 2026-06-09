## Why

La plataforma carece de gestión centralizada de programas de materias y de un calendario de evaluaciones. Coordinadores y docentes no tienen dónde registrar formalmente el programa vigente por materia × carrera × cohorte, ni las fechas de parciales, TPs y coloquios, impidiendo la comunicación estructurada hacia el aula virtual del LMS.

## What Changes

- Nuevo modelo `ProgramaMateria` (E16): asocia un documento de programa a una combinación materia × carrera × cohorte. La referencia al archivo es opaca (puntero al servicio de almacenamiento, no path de disco).
- Nuevo modelo `FechaAcademica` (E15): calendariza instancias evaluativas (Parcial, TP, Coloquio, Recuperatorio) por materia × cohorte × número.
- Endpoint `/api/programas`: upload del documento y asociación materia × carrera × cohorte. Permiso requerido: `estructura:gestionar`.
- Endpoint `/api/fechas-academicas`: CRUD completo de fechas evaluativas, con listado tabular y vista calendario.
- Generación de fragmento de contenido (texto estructurado) listo para publicar en el aula virtual del LMS (F5.4).
- Migración Alembic `0NN_programa_materia_fecha_academica`.

## Capabilities

### New Capabilities

- `programas-materia`: Gestión del documento oficial de programa por materia × carrera × cohorte. Permite subir, asociar y recuperar la referencia opaca al archivo. Requiere permiso `estructura:gestionar`.
- `fechas-academicas`: CRUD de fechas de evaluaciones (Parcial, TP, Coloquio, Recuperatorio) por materia × cohorte. Incluye listado tabular, calendario visual y generación de fragmento para LMS.

### Modified Capabilities

(ninguna — no hay cambios a nivel de requisitos en specs existentes)

## Impact

- **Nuevas tablas**: `programa_materia`, `fecha_academica` (ambas con `tenant_id`, soft delete, UUID como PK).
- **Nuevos routers FastAPI**: `app/routers/programas.py`, `app/routers/fechas_academicas.py`.
- **Nuevos servicios y repositorios**: en `app/services/` y `app/repositories/` siguiendo la arquitectura Routers → Services → Repositories → Models.
- **Migración Alembic**: `alembic/versions/0NN_programa_materia_fecha_academica.py`.
- **Permisos RBAC**: `estructura:gestionar` requerido en ambos endpoints (roles COORDINADOR y ADMIN según `03_actores_y_roles.md`).
- **Sin dependencias externas nuevas**: la referencia opaca de archivo no impone integración con storage en este change (la referencia se almacena como texto, la integración real es responsabilidad del cliente).
