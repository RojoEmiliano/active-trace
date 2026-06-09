## 1. Schemas Pydantic v2

- [x] 1.1 Crear `backend/app/schemas/auditoria.py` con `AuditoriaLogItemSchema` (campos de AuditLog: id, fecha_hora, actor_id, materia_id, accion, detalle, filas_afectadas, ip, user_agent, impersonado_id) con `extra='forbid'`
- [x] 1.2 Agregar `AuditoriaLogResponseSchema` con `items: list[AuditoriaLogItemSchema]` y `total: int`
- [x] 1.3 Agregar `AccionesPorDiaSchema` (`fecha: date`, `total: int`)
- [x] 1.4 Agregar `ComunicacionPorDocenteSchema` (`actor_id: UUID`, `estado_comunicacion: str`, `total: int`)
- [x] 1.5 Agregar `InteraccionDocenterMateriaSchema` (`actor_id: UUID`, `materia_id: UUID | None`, `accion: str`, `total: int`)
- [x] 1.6 Agregar `AuditoriaPanelResponseSchema` con las cuatro secciones: `acciones_por_dia`, `comunicaciones_por_docente`, `interacciones_por_docente_materia`, `ultimas_acciones`
- [x] 1.7 Agregar `AuditoriaPanelQuerySchema` y `AuditoriaLogQuerySchema` como schemas de query params (campos: `fecha_desde`, `fecha_hasta`, `materia_id`, `usuario_id`, `accion`, `limite`, `offset`, `limit`)

## 2. Extensión de AuditRepository

- [x] 2.1 Agregar método async `list_log(tenant_id, *, offset, limit, fecha_desde, fecha_hasta, materia_id, usuario_id, accion, materia_ids)` → `tuple[list[AuditLog], int]` en `backend/app/repositories/audit_repo.py`
- [x] 2.2 Agregar método async `metrics_acciones_por_dia(tenant_id, *, fecha_desde, fecha_hasta, materia_ids)` → `list[dict]` con GROUP BY DATE(fecha_hora)
- [x] 2.3 Agregar método async `metrics_comunicaciones_por_docente(tenant_id, *, fecha_desde, fecha_hasta, materia_ids)` → `list[dict]` filtrando acciones COMUNICACION_* y agrupando por actor_id y tipo
- [x] 2.4 Agregar método async `metrics_interacciones_por_docente_materia(tenant_id, *, fecha_desde, fecha_hasta, materia_ids, usuario_id)` → `list[dict]` con GROUP BY actor_id, materia_id, accion
- [x] 2.5 Agregar método async `latest_actions(tenant_id, *, limit, fecha_desde, fecha_hasta, materia_ids, usuario_id)` → `list[AuditLog]` ordenado por fecha_hora DESC

## 3. Servicio de Auditoría

- [x] 3.1 Crear `backend/app/services/auditoria_service.py` con clase `AuditoriaService`
- [x] 3.2 Implementar `get_materia_ids_for_coordinador(session, actor_id, tenant_id)` — consulta asignaciones vigentes del coordinador y devuelve lista de materia_ids
- [x] 3.3 Implementar `get_panel(session, *, actor_id, tenant_id, rol, query_params)` — resuelve scope, llama los cuatro métodos del repo y devuelve `AuditoriaPanelResponseSchema`
- [x] 3.4 Implementar `get_log(session, *, actor_id, tenant_id, rol, query_params)` — resuelve scope, llama `list_log` y devuelve `AuditoriaLogResponseSchema`
- [x] 3.5 Asegurar que el scope `materia_ids` para COORDINADOR siempre se aplica (nunca bypasseable por parámetros de la request)

## 4. Router de Auditoría

- [x] 4.1 Crear `backend/app/api/v1/routers/auditoria.py` con dos endpoints: `GET /panel` y `GET /log`
- [x] 4.2 Aplicar `require_permission("auditoria:ver")` en ambos endpoints (fail-closed: sin permiso → 403)
- [x] 4.3 Resolver identidad exclusivamente desde JWT (`current_user` de la sesión, nunca de la request body/path)
- [x] 4.4 Delegar a `AuditoriaService` — sin lógica de negocio en el router
- [x] 4.5 Registrar el router en `backend/app/main.py` con prefix `/api/v1/auditoria` y tag `auditoria`

## 5. Seed del Permiso

- [x] 5.1 Crear migración `013_auditoria_panel_seed.py` para insertar `auditoria:ver` en tabla `permisos` con `INSERT ... ON CONFLICT DO NOTHING`
- [x] 5.2 Verificar que los roles ADMIN y COORDINADOR tengan el permiso `auditoria:ver` asignado en el seed (también FINANZAS y NEXO, según la matriz de C-04)

## 6. Tests Unitarios (TDD — Strict)

- [x] 6.1 Crear `backend/tests/test_auditoria_service.py` — test de safety net primero (AuditRepository sin update/delete)
- [x] 6.2 Test RED: `get_panel` devuelve scope vacío si COORDINADOR no tiene materias asignadas
- [x] 6.3 Test GREEN + TRIANGULATE: `get_panel` para ADMIN no filtra por materia_ids
- [x] 6.4 Test RED/GREEN: `get_log` aplica filtro `materia_ids` cuando el rol es COORDINADOR
- [x] 6.5 Test RED/GREEN: COORDINADOR no ve registros de materias ajenas (regla de seguridad)
- [x] 6.6 Test de paginación: `limit` se aplica correctamente; cap de 500 se respeta
- [x] 6.7 Test de filtro por acción: solo devuelve registros con el código de acción indicado
- [x] 6.8 Test de métricas acciones_por_dia: agrupación por fecha correcta
- [x] 6.9 Test de métricas comunicaciones_por_docente: solo cuenta acciones COMUNICACION_*

## 7. Tests de Integración

- [x] 7.1 Crear `backend/tests/test_auditoria_endpoints.py` con DB de test real (no mock)
- [x] 7.2 Test: ADMIN puede acceder a `GET /panel` y `GET /log` → HTTP 200
- [x] 7.3 Test: COORDINADOR accede y solo ve registros de sus materias → HTTP 200, datos acotados
- [x] 7.4 Test: PROFESOR recibe HTTP 403 en ambos endpoints
- [x] 7.5 Test: request sin token recibe HTTP 401
- [x] 7.6 Test: filtros de fecha acotan resultados correctamente
- [x] 7.7 Test: `limite` y paginación funcionan en `GET /log`
- [x] 7.8 Verificar cobertura ≥ 80% líneas del módulo de auditoría, ≥ 90% de las reglas de negocio (scope, guard, paginación)
