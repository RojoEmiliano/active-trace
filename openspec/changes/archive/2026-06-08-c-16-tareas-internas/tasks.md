## 1. Migración de base de datos

- [x] 1.1 Crear migración Alembic `0NN_tarea_comentario_tarea.py` con tabla `tarea` (campos: id UUID PK, tenant_id, materia_id nullable, asignado_a, asignado_por, estado enum, descripcion, contexto_id nullable, created_at, updated_at, deleted_at)
- [x] 1.2 Agregar tabla `comentario_tarea` a la misma migración (campos: id UUID PK, tenant_id, tarea_id FK, autor_id FK, texto, creado_at)
- [x] 1.3 Crear índices compuestos en la migración: `ix_tarea_tenant_asignado_a (tenant_id, asignado_a)`, `ix_tarea_tenant_estado (tenant_id, estado)`, `ix_tarea_tenant_materia (tenant_id, materia_id)`
- [x] 1.4 Verificar que `alembic upgrade head` ejecuta sin errores y `alembic downgrade -1` hace rollback limpio

## 2. Modelos SQLAlchemy

- [x] 2.1 Crear `app/modules/tareas/models.py` con el modelo `Tarea` (columnas según migración, relaciones a `Usuario` x2 y `Materia`, soft delete con `deleted_at`)
- [x] 2.2 Agregar modelo `ComentarioTarea` en el mismo archivo (relación a `Tarea` y `Usuario`)
- [x] 2.3 Crear enum `EstadoTarea` con valores `Pendiente`, `En progreso`, `Resuelta`, `Cancelada`

## 3. Schemas Pydantic

- [x] 3.1 Crear `app/modules/tareas/schemas.py` con `TareaCreate` (asignado_a, descripcion, materia_id optional, contexto_id optional) — `model_config = ConfigDict(extra='forbid')`
- [x] 3.2 Agregar `TareaResponse` con todos los campos públicos incluyendo timestamps
- [x] 3.3 Agregar `TareaAsignarRequest` con `asignado_a: UUID`
- [x] 3.4 Agregar `TareaEstadoRequest` con `estado: EstadoTarea`
- [x] 3.5 Agregar `ComentarioCreate` con `texto: str` (non-empty) y `ComentarioResponse`
- [x] 3.6 Agregar schemas de paginación/listado: `TareaListResponse` y `ComentarioListResponse`

## 4. Repositorio

- [x] 4.1 Crear `app/modules/tareas/repository.py` con `TareaRepository` (métodos: `create`, `get_by_id`, `list_by_asignado`, `list_all`, `update_estado`, `update_asignado`, soft_delete)
- [x] 4.2 Implementar `list_by_asignado` con filtros opcionales `estado` y `materia_id` y soporte de paginación
- [x] 4.3 Implementar `list_all` con filtros opcionales `asignado_a`, `asignado_por`, `materia_id`, `estado`, búsqueda `q` (ILIKE en descripcion) y paginación
- [x] 4.4 Usar `SELECT FOR UPDATE` en el método de lectura previo a cambio de estado para prevenir condiciones de carrera
- [x] 4.5 Crear `ComentarioTareaRepository` con métodos `create` y `list_by_tarea`
- [x] 4.6 Todos los métodos del repository deben filtrar por `tenant_id` por defecto

## 5. Servicio

- [x] 5.1 Crear `app/modules/tareas/service.py` con `TareaService` e inyección de `TareaRepository` y `AuditLogService`
- [x] 5.2 Implementar `TRANSICIONES_VALIDAS: dict[EstadoTarea, set[EstadoTarea]]` como constante del módulo
- [x] 5.3 Implementar método `crear_tarea` que toma `asignado_por` de la sesión y lanza auditoría `TAREA_CREAR`
- [x] 5.4 Implementar método `cambiar_estado` con validación de transición vía `TRANSICIONES_VALIDAS`, raise `InvalidTransitionError` si inválida, y auditoría `TAREA_ESTADO_CAMBIAR` con estado anterior y nuevo en detalle
- [x] 5.5 Implementar método `delegar_tarea` que valida que `asignado_a` pertenece al mismo tenant, actualiza y audita con `TAREA_DELEGAR`
- [x] 5.6 Implementar método `agregar_comentario` con `autor_id` desde sesión
- [x] 5.7 Implementar métodos `mis_tareas` y `listar_todas` que delegan filtros al repository

## 6. Router y endpoints

- [x] 6.1 Crear `app/modules/tareas/router.py` con prefijo `/api/tareas` y tag `tareas`
- [x] 6.2 Implementar `POST /api/tareas` → crear tarea; guard `require_permission("tareas:gestionar")`
- [x] 6.3 Implementar `GET /api/tareas/mis-tareas` → listado propio con query params `estado`, `materia_id`, paginación
- [x] 6.4 Implementar `GET /api/tareas` → vista global; guard `require_permission("tareas:gestionar")` + validar rol COORDINADOR/ADMIN en servicio o con permiso adicional
- [x] 6.5 Implementar `PATCH /api/tareas/{id}/asignar` → delegar tarea
- [x] 6.6 Implementar `PATCH /api/tareas/{id}/estado` → cambiar estado
- [x] 6.7 Implementar `POST /api/tareas/{id}/comentarios` → agregar comentario
- [x] 6.8 Implementar `GET /api/tareas/{id}/comentarios` → listar comentarios de una tarea ordenados por `creado_at` asc
- [x] 6.9 Registrar el router en `app/main.py` o en el router principal del proyecto

## 7. Tests

- [x] 7.1 Crear `tests/tareas/test_tarea_create.py` — test alta exitosa, alta sin materia (institucional), alta con asignado_a de otro tenant (espera 422), alta sin permiso (espera 403)
- [x] 7.2 Crear `tests/tareas/test_tarea_asignacion.py` — test delegación exitosa con trazabilidad, delegación a usuario de otro tenant (422), delegación de tarea Resuelta (409)
- [x] 7.3 Crear `tests/tareas/test_tarea_estado.py` — test todas las transiciones válidas, transición inválida (422), intento en tarea de otro tenant (404)
- [x] 7.4 Crear `tests/tareas/test_comentarios.py` — test agregar comentario, listado en orden cronológico, comentario en tarea inexistente (404), intento de update/delete (405)
- [x] 7.5 Crear `tests/tareas/test_listado.py` — test mis-tareas con y sin filtros, vista global con filtros combinados, búsqueda por descripción, aislamiento de tenant
- [ ] 7.6 Verificar cobertura ≥ 80% líneas y ≥ 90% reglas de negocio del módulo con `pytest --cov=app/modules/tareas`
