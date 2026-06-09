## Context

La tabla `audit_log` existe y es inmutable desde C-05. El repositorio `AuditRepository` solo expone `create`. El sistema registra toda acción significativa, pero no hay ningún endpoint que exponga esa información a COORDINADOR ni ADMIN.

Este change agrega la capa de **lectura** sobre `audit_log`:
- Dos endpoints REST (`/auditoria/panel` y `/auditoria/log`).
- Un servicio que construye las agregaciones.
- Extensión del repositorio con métodos de consulta (sin alterar la inmutabilidad de escritura).
- Guard `auditoria:ver` con scope diferenciado por rol.

El modelo `AuditLog`, la migración 004 y los triggers de inmutabilidad no se tocan.

## Goals / Non-Goals

**Goals:**
- Exponer métricas de uso (acciones por día, estado de comunicaciones, interacciones por docente × materia) sobre los datos ya existentes en `audit_log`.
- Log paginado de acciones con filtros por fecha, materia, usuario y tipo de acción.
- Guard `auditoria:ver`: ADMIN ve todo el tenant; COORDINADOR solo registros de materias propias.
- Seed del permiso `auditoria:ver` en la tabla `permisos`.
- Cobertura de tests ≥ 80% líneas, ≥ 90% reglas de negocio (incluye scope propio).

**Non-Goals:**
- Cambios de schema o nuevas migraciones de Alembic.
- Escrituras, cancelaciones ni modificaciones sobre `audit_log`.
- Exportación a archivo (CSV/XLSX) — fuera del scope de F9.1/F9.2 tal como están definidas.
- Frontend / interfaz de usuario (scope de otro change).
- Notificaciones o alertas automáticas sobre inactividad docente.

## Decisions

### D-01: Extensión de AuditRepository en lugar de repositorio nuevo

`AuditRepository` se extiende con métodos de lectura (`list_log`, `metrics_acciones_por_dia`, `metrics_comunicaciones_por_docente`, `metrics_interacciones_por_docente_materia`). No se crea un repositorio separado porque el dominio es el mismo: `AuditLog`. Los métodos de escritura permanecen intactos.

**Alternativa descartada**: repositorio de solo lectura separado (`AuditReadRepository`). Agrega complejidad sin beneficio real ya que el modelo es el mismo.

### D-02: Agregaciones en PostgreSQL, no en Python

Las agrupaciones (`COUNT(*) GROUP BY actor_id, materia_id, DATE(fecha_hora)`) se calculan en una sola query SQL usando SQLAlchemy 2.0 async, no cargando todos los registros a memoria. Para el volumen esperado (decenas de miles de filas), esto es suficiente y evita dependencias de caching.

**Alternativa descartada**: materializar vistas o tablas de métricas. Introduce complejidad operacional innecesaria para el MVP.

### D-03: Scope propio del COORDINADOR — join con Asignacion

El COORDINADOR solo ve registros donde `materia_id IN (SELECT materia_id FROM asignaciones WHERE usuario_id = actor_sesion AND vigente)`. Este filtro se aplica **siempre** en el repositorio cuando el rol es COORDINADOR — nunca se expone un parámetro de override. La identidad y el tenant se resuelven desde la sesión JWT, no de la request.

**Alternativa descartada**: enviar lista de `materia_id` desde el service. Podría derivar en filtros inconsistentes si se introduce lógica fuera del repositorio.

### D-04: Paginación por cursor (offset/limit) para el log completo

`GET /auditoria/log` usa paginación `offset`/`limit` con un máximo de 500 registros por página (configurable). No se implementa cursor-based pagination por simplicidad. El defecto del log de últimas acciones en el panel es 200 registros.

### D-05: Seed del permiso `auditoria:ver` en migration o script

El permiso `auditoria:ver` se inserta en la tabla `permisos` vía `INSERT ... ON CONFLICT DO NOTHING` en la misma migración Alembic que crea el router, o como script de seed si el proyecto tiene un mecanismo de seed independiente. Se verifica si existe antes de insertar.

**Decisión final**: usar el patrón establecido en C-05 (INSERT en migración con ON CONFLICT DO NOTHING).

### D-06: Estructura de módulo

```
backend/app/
├── api/v1/routers/auditoria.py          # Router con 2 endpoints
├── services/auditoria_service.py        # Lógica de negocio y scope
├── repositories/audit_repo.py           # Extensión con métodos de lectura
└── schemas/auditoria.py                 # DTOs request/response Pydantic v2
```

Los tests viven en:
```
backend/tests/
├── unit/test_auditoria_service.py
└── integration/test_auditoria_endpoints.py
```

## Risks / Trade-offs

- **[Riesgo] Queries lentas con volumen alto de audit_log** → Mitigación: el índice compuesto `(tenant_id, fecha_hora)` creado en C-05 ya cubre los filtros principales. Se agrega `materia_id` al índice si los benchmarks muestran degradación.
- **[Riesgo] Scope propio del COORDINADOR es complejo** → Mitigación: test de integración explícito que verifica que un COORDINADOR no puede ver registros de materias ajenas. Es una regla de seguridad, no de presentación.
- **[Trade-off] Agregaciones en SQL sincronizan lentamente si el tenant tiene millones de filas** → Aceptado para MVP. Si el volumen crece, se puede agregar un índice parcial o una vista materializada en una iteración posterior.

## Migration Plan

1. Crear permiso `auditoria:ver` con `INSERT ... ON CONFLICT DO NOTHING` (nueva migración 00X o script de seed según el patrón del proyecto).
2. Agregar métodos de lectura a `AuditRepository`.
3. Crear `auditoria_service.py` con la lógica de scope y agregaciones.
4. Crear `schemas/auditoria.py` con los DTOs.
5. Crear `api/v1/routers/auditoria.py` y registrar en el router principal.
6. Ejecutar tests — deben pasar con ≥ 80% cobertura.
7. No hay rollback complejo: si se revierte, solo se desregistra el router y se elimina el permiso del seed (no hay cambios de schema).

## Open Questions

- **OQ-01**: ¿El permiso `auditoria:ver` debe asignarse automáticamente al rol ADMIN y COORDINADOR en el seed, o se asigna manualmente por el operador del tenant? Asumimos asignación automática en seed (consistente con otros permisos del sistema).
- **OQ-02**: ¿La columna `materia_id` en `audit_log` ya tiene FK habilitada? El modelo dice `nullable=True` sin FK (comentario dice "FK deferred to C-06"). Si C-06 no está completo, el join para scope del COORDINADOR debe hacerse por valor de campo, no por constraint. Asumimos que C-06/C-07 están completos antes de este change (gates del roadmap).
