## Why

El equipo docente y de coordinación carece de un mecanismo formal para asignar, delegar y rastrear tareas operativas entre sus miembros. Hoy esas tareas se gestionan fuera del sistema (mensajes, correo, notas informales), lo que genera pérdida de trazabilidad, duplicación de esfuerzos y dificultad para que coordinación haga seguimiento del estado real. La plataforma ya gestiona encuentros, guardias y comunicaciones; las tareas internas son el eslabón faltante para cerrar el ciclo de coordinación del equipo.

## What Changes

- Se introduce la entidad `Tarea` (E12) con ciclo de vida Pendiente → En progreso → Resuelta / Cancelada, con trazabilidad de asignador y asignado.
- Se introduce la entidad `ComentarioTarea` para el hilo de seguimiento asincrónico de cada tarea.
- Se expone el endpoint `/api/tareas/*` protegido con el guard `tareas:gestionar`.
- Los docentes (TUTOR, PROFESOR, COORDINADOR) pueden ver sus tareas asignadas (F8.1), delegar tareas a otros docentes (F8.2) y agregar comentarios al workflow.
- COORDINADOR y ADMIN cuentan con una vista global de todas las tareas del tenant con filtros avanzados (F8.3).
- Se genera la migración `0NN: tarea, comentario_tarea`.
- El módulo soporta alto volumen: cientos de tareas activas simultáneas en el período activo.

## Capabilities

### New Capabilities

- `tareas-internas`: Gestión completa del workflow de tareas internas entre roles docentes y de coordinación. Cubre creación, asignación, delegación, transición de estados, comentarios en hilo y administración global con filtros.

### Modified Capabilities

<!-- No hay capabilities existentes que cambien sus requisitos especificados. -->

## Impact

- **Nuevas tablas**: `tarea`, `comentario_tarea` (migración Alembic).
- **Nuevo módulo backend**: `app/modules/tareas/` con modelos, schemas, repositories, services y routers.
- **Nuevo permiso**: `tareas:gestionar` requerido en todos los endpoints del módulo.
- **Auditoría**: las acciones de alta, cambio de estado y comentario generan registros en `AuditLog`.
- **Dependencia**: requiere C-07 (audit-log) completado para registrar acciones.
- **Performance**: índices en `(tenant_id, asignado_a)`, `(tenant_id, estado)` y `(tenant_id, materia_id)` para soportar el volumen esperado.
