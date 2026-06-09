## Context

El módulo de tareas internas es un sistema de coordinación asincrónica entre roles docentes y de coordinación. El sistema ya cuenta con los patrones establecidos de Clean Architecture (Routers → Services → Repositories → Models), row-level multi-tenancy, RBAC con `require_permission`, soft-delete y auditoría (C-07 completado).

El módulo de tareas tiene requisitos de **alto volumen**: cientos de tareas activas simultáneas durante el período activo. Las queries más frecuentes son `GET /api/tareas/mis-tareas` (por cada docente al cargar su panel) y el listado global con filtros (por coordinación). Los índices son críticos para que estas consultas escalen.

La entidad `Tarea` referencia a `Usuario` dos veces (asignado_a y asignado_por) y opcionalmente a `Materia`. `ComentarioTarea` es un hilo append-only dependiente de `Tarea`.

## Goals / Non-Goals

**Goals:**
- Implementar CRUD completo de `Tarea` y `ComentarioTarea` siguiendo la arquitectura establecida del proyecto.
- Máquina de estados explícita para las transiciones de `Tarea` con validación en la capa de servicio.
- Índices para soportar el volumen esperado (cientos de tareas activas por tenant).
- Auditoría de todas las acciones significativas vía el módulo C-07.
- Permiso `tareas:gestionar` como guard único del módulo.

**Non-Goals:**
- Notificaciones push o emails al asignado cuando se crea o reasigna una tarea (fuera de scope de este change).
- Adjuntos o imágenes en comentarios.
- Historial de estados (event sourcing) — solo se almacena el estado actual.
- SLA o fechas de vencimiento de tareas (no está en el modelo E12).

## Decisions

### D1: Máquina de estados en la capa de servicio
Las transiciones de estado se validan en `TareaService`, no en el router ni en el modelo. El servicio recibe `(tarea_actual, nuevo_estado)` y evalúa si la transición es válida según la tabla de transiciones definida en la spec.

**Alternativa descartada**: validación en el modelo SQLAlchemy. Mezclaría lógica de negocio con persistencia, violando la separación de capas del proyecto.

### D2: Tabla de transiciones como constante del servicio
Se define `TRANSICIONES_VALIDAS: dict[EstadoTarea, set[EstadoTarea]]` como constante del módulo de servicio, no como configuración de base de datos. Las transiciones son estables para el dominio actual.

### D3: `asignado_por` inmutable post-creación
El campo `asignado_por` se toma de la sesión al crear la tarea y no puede modificarse vía API. La delegación (`PATCH /asignar`) solo actualiza `asignado_a`. Esto preserva trazabilidad del creador original.

**Alternativa considerada**: permitir que el coordinador cambie `asignado_por`. Descartada porque diluye la trazabilidad que es el valor central del módulo.

### D4: Comentarios son append-only (inmutables)
`ComentarioTarea` no tiene endpoints de UPDATE ni DELETE. Esto garantiza el hilo de seguimiento como registro fiel del workflow. Consistente con el principio de auditoría append-only del proyecto.

### D5: Índices compuestos para soportar alto volumen
Se crean tres índices en la migración:
- `ix_tarea_tenant_asignado_a` → `(tenant_id, asignado_a)` — soporta `GET /mis-tareas`
- `ix_tarea_tenant_estado` → `(tenant_id, estado)` — soporta filtros por estado
- `ix_tarea_tenant_materia` → `(tenant_id, materia_id)` — soporta filtros por materia

### D6: Soft delete en Tarea, no en ComentarioTarea
`Tarea` lleva `deleted_at` para soft delete. `ComentarioTarea` no tiene soft delete: si la tarea se elimina (soft), sus comentarios quedan huérfanos pero no se exponen via API (el join filtra por tarea activa). Esto simplifica el modelo sin comprometer la auditoría.

### D7: Un solo permiso `tareas:gestionar` para todo el módulo
Todos los endpoints requieren `tareas:gestionar`. La distinción entre "ver mis tareas" vs "vista global" se resuelve en la lógica del servicio (el PROFESOR solo ve las propias; COORDINADOR/ADMIN ven todo el tenant). No se crean permisos adicionales como `tareas:ver` o `tareas:admin` para este change.

**Alternativa considerada**: dos permisos `tareas:ver` y `tareas:admin`. Descartada para no complicar la matriz de permisos sin necesidad; el scope del cambio no lo requiere y puede refinarse en un change posterior.

### D8: Endpoint `/api/tareas` vs `/api/tareas/mis-tareas`
Se exponen dos endpoints GET diferenciados:
- `GET /api/tareas/mis-tareas` → siempre filtra por `asignado_a = usuario_sesion` (todos los roles).
- `GET /api/tareas` → vista global, accesible solo para COORDINADOR/ADMIN.

Esto evita un parámetro `?scope=mio|global` ambiguo y hace explícito el contrato de cada endpoint.

## Risks / Trade-offs

- **[Riesgo] Volume queries sin índices** → el endpoint `GET /api/tareas/mis-tareas` puede degradar con cientos de tareas si no hay índice en `(tenant_id, asignado_a)`. **Mitigación**: los índices D5 se crean en la migración, no en un patch posterior.

- **[Riesgo] Condición de carrera en cambio de estado concurrente** → dos requests simultáneos podrían llevar una tarea a un estado inconsistente. **Mitigación**: se usa `SELECT FOR UPDATE` en el repository al leer la tarea antes de actualizar el estado.

- **[Trade-off] Un permiso único simplifica pero limita granularidad** → si en el futuro se quiere que TUTOR solo vea sus tareas y no pueda crear, se necesitará refinar los permisos. Aceptable para este change; el scope actual no lo requiere.

- **[Riesgo] `contexto_id` es una referencia opaca sin FK** → el campo apunta a "otra entidad del dominio" sin FK real. En el modelo E12 es `UUID nullable`. No se valida la existencia del registro referenciado (puede ser de cualquier tabla). **Mitigación**: se documenta como referencia opaca; la validación semántica es responsabilidad del llamador.

## Migration Plan

1. Crear migración Alembic `0NN_tarea_comentario_tarea.py` con:
   - Tabla `tarea` con todos los campos de E12 + `created_at`, `updated_at`, `deleted_at`.
   - Tabla `comentario_tarea` con todos los campos.
   - Índices compuestos listados en D5.
2. La migración es non-destructive (solo agrega tablas nuevas).
3. Rollback: `drop table comentario_tarea; drop table tarea;` — sin impacto en datos existentes.

No hay migración de datos existentes (módulo nuevo).

## Open Questions

- **OQ-1**: ¿El permiso `tareas:gestionar` debe asignarse a TUTOR en la seed de roles, o solo a PROFESOR/COORDINADOR/ADMIN? El modelo E12 no lo especifica explícitamente. La KB menciona que F8.1 aplica a TUTOR, PROFESOR y COORDINADOR — por lo tanto TUTOR debería tener el permiso.
- **OQ-2**: ¿Las tareas sin `materia_id` (institucionales) son visibles para todos los COORDINADOR/ADMIN del tenant, o solo para el creador? El modelo E12 no distingue. Decisión provisional: visibles para COORDINADOR/ADMIN de todo el tenant.
- **OQ-3**: ¿La búsqueda libre por `descripcion` en F8.3 debe soportar texto parcial con `ILIKE` o búsqueda full-text? Decisión provisional: `ILIKE %texto%` — suficiente para el volumen esperado y sin dependencias adicionales.
