## Why

El sistema carece de un módulo de coloquios: hoy no existe forma de crear convocatorias de evaluación oral, habilitar alumnos a reservar su turno ni controlar cupos disponibles. Coordinadores y profesores gestionan esto fuera de la plataforma, perdiendo trazabilidad completa sobre reservas y resultados finales.

## What Changes

- Nuevos modelos de persistencia: `Evaluacion`, `ReservaEvaluacion`, `ResultadoEvaluacion` con multi-tenancy y soft delete.
- Migración Alembic `0NN` que crea las tablas `evaluacion`, `reserva_evaluacion`, `resultado_evaluacion`.
- API REST `/api/coloquios/*` con separación de roles: COORDINADOR/ADMIN gestionan convocatorias; ALUMNO reserva su turno.
- Flujo de creación de convocatoria (F7.3): materia + instancia + días disponibles + cupos por día.
- Importación de alumnos habilitados a una convocatoria (F7.2): upsert sobre el padrón de candidatos.
- Reserva de turno (F7, FL-07): el ALUMNO elige un día con cupo disponible; el cupo se decrementa atómicamente. Sin cupo disponible → 409 Conflict.
- Cancelación de reserva: estado pasa a `Cancelada`; el cupo se libera.
- Panel de métricas (F7.1): convocados totales, instancias activas, reservas activas, notas registradas.
- Listado de convocatorias (F7.4): tabla con métricas operativas por convocatoria.
- Administración global (F7.5): gestión de convocatorias, registro de resultados, agenda de reservas activas.
- Registro de resultados: COORDINADOR/ADMIN cargan la nota final por alumno en `ResultadoEvaluacion`.
- Auditoría: creación de convocatoria, reserva, cancelación y registro de resultado generan entradas en `AuditLog`.

## Capabilities

### New Capabilities

- `coloquios-convocatorias`: Gestión completa de convocatorias de coloquio (CRUD), importación de alumnos habilitados, métricas operativas y administración global.
- `coloquios-reservas`: Reserva y cancelación de turnos por ALUMNO con control de cupo atómico y agenda de reservas activas.
- `coloquios-resultados`: Registro y consulta consolidada de resultados finales de coloquio por convocatoria.

### Modified Capabilities

<!-- No hay specs existentes que cambien requisitos — este módulo es enteramente nuevo. -->

## Impact

- **Backend**: nuevos módulos en `app/models/`, `app/repositories/`, `app/services/`, `app/api/v1/routers/coloquios/`; nueva migración Alembic.
- **Base de datos**: tres tablas nuevas; requiere migración limpia sobre schema actual (depende de C-07 que provee `usuario` y estructura académica).
- **Permisos RBAC**: nuevas acciones `coloquios:gestionar` (COORDINADOR, ADMIN) y `coloquios:reservar` (ALUMNO); registrar en semilla de permisos.
- **Auditoría**: cuatro nuevos códigos de acción (`COLOQUIO_CREAR`, `COLOQUIO_ALUMNO_IMPORTAR`, `COLOQUIO_RESERVA_CREAR`, `COLOQUIO_RESULTADO_REGISTRAR`).
- **Testing**: suite de pytest con ≥80% cobertura de líneas y ≥90% cobertura de reglas de negocio (cupo, reserva, conflicto).
- **Sin dependencias externas nuevas**: usa el stack existente (FastAPI, SQLAlchemy 2 async, Pydantic v2, PostgreSQL).
