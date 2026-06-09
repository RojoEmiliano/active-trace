## Why

C-07 creó el modelo `Asignacion` y el CRUD base. Ahora el sistema necesita las operaciones de alto nivel que los coordinadores ejecutan al inicio de cada cuatrimestre: clonar el equipo del período anterior, asignar en bloque, ajustar vigencias colectivamente y exportar el equipo. Sin estas operaciones, el setup cuatrimestral requiere asignar manualmente cada docente, lo que es inviable a escala.

## What Changes

- **`GET /api/v1/equipos/mis-asignaciones`** — vista del docente autenticado: sus propias asignaciones con contexto académico completo (F4.2). Requiere solo autenticación, sin permiso adicional.
- **`GET /api/v1/equipos`** — listado con filtros por materia, carrera, cohorte, usuario, rol, vigencia (F4.3). Requiere `equipos:asignar`.
- **`POST /api/v1/equipos/masiva`** — asignación en bloque: crea N asignaciones en una transacción atómica para un conjunto de usuarios × materia × carrera × cohorte × rol × vigencia (F4.4, RN-30).
- **`POST /api/v1/equipos/clonar`** — clonar equipo entre períodos (F4.5, RN-12): duplica todas las asignaciones vigentes de una tripleta `materia × carrera × cohorte` origen hacia una cohorte destino con nuevas fechas de vigencia.
- **`PATCH /api/v1/equipos/vigencia`** — modificar vigencia en bloque: actualiza `desde`/`hasta` de todas las asignaciones de un equipo (`materia × carrera × cohorte`) en una operación (F4.6).
- **`GET /api/v1/equipos/exportar`** — exportar equipo a CSV: descarga las asignaciones del equipo con todos los campos de contexto (F4.7).
- Audit entries: `EQUIPO_ASIGNACION_MASIVA`, `EQUIPO_CLONAR`, `EQUIPO_VIGENCIA_MODIFICAR`.

## Capabilities

### New Capabilities
- `equipos-docentes`: operaciones de alto nivel sobre asignaciones de equipos (mis-equipos, masiva, clonar, vigencia en bloque, exportar). No introduce nuevos modelos — opera sobre `Asignacion` existente.

### Modified Capabilities
*(sin cambios de requirements en specs existentes)*

## Impact

- **Modelos**: ninguno nuevo. Lee y escribe `Asignacion`, `Usuario`, `Rol`, `Materia`, `Carrera`, `Cohorte`.
- **Nuevos archivos**: `app/services/equipo_service.py`, `app/api/v1/routers/equipos.py`, `app/schemas/equipo.py`.
- **Migración**: no requerida (no hay cambios de schema).
- **Guard reusado**: `require_permission("equipos:asignar")` de C-07 — sin nuevos permisos.
- **Operaciones con riesgo**: `clonar` y `masiva` crean múltiples `Asignacion` en una transacción; `vigencia` modifica registros en masa. Son las razones del Governance ALTO — requieren atomicidad y auditoría robusta.
- **Dependencias**: `C-07` (modelo `Asignacion`, `AsignacionRepository`).
