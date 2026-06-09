## ADDED Requirements

### Requirement: Guard auditoria:ver con scope diferenciado por rol
El sistema SHALL proteger todos los endpoints de auditoría con el permiso `auditoria:ver`. ADMIN SHALL ver todos los registros del tenant. COORDINADOR SHALL ver únicamente los registros donde `materia_id` pertenece a sus asignaciones vigentes. Ningún otro rol SHALL tener acceso. La identidad y el tenant se resuelven exclusivamente desde la sesión JWT.

#### Scenario: ADMIN accede sin restricción de materia
- **WHEN** un usuario con rol ADMIN y permiso `auditoria:ver` consulta el panel
- **THEN** el sistema devuelve registros de todas las materias del tenant sin filtro de materia

#### Scenario: COORDINADOR solo ve materias propias
- **WHEN** un usuario con rol COORDINADOR y permiso `auditoria:ver` consulta el panel
- **THEN** el sistema devuelve únicamente registros donde `materia_id` pertenece a las asignaciones vigentes del COORDINADOR

#### Scenario: COORDINADOR no ve registros de materias ajenas
- **WHEN** un COORDINADOR consulta el panel y existen registros de `materia_id` no asignadas a él
- **THEN** esos registros no aparecen en la respuesta

#### Scenario: Rol sin permiso recibe 403
- **WHEN** un usuario con rol PROFESOR o TUTOR intenta acceder a cualquier endpoint de auditoría
- **THEN** el sistema devuelve HTTP 403 Forbidden

#### Scenario: Request sin JWT recibe 401
- **WHEN** se hace una petición a un endpoint de auditoría sin token de sesión
- **THEN** el sistema devuelve HTTP 401 Unauthorized

### Requirement: Endpoint GET /api/v1/auditoria/panel — métricas de uso
El sistema SHALL exponer un endpoint `GET /api/v1/auditoria/panel` que devuelva cuatro secciones de métricas calculadas sobre `audit_log`: (1) acciones por día, (2) estado de comunicaciones por docente, (3) interacciones por docente × materia, (4) log de últimas N acciones (defecto 200, configurable). Todos los filtros de query son opcionales: `fecha_desde`, `fecha_hasta`, `materia_id`, `usuario_id`. El scope de tenant y de rol se aplica siempre independientemente de los filtros.

#### Scenario: Panel sin filtros devuelve todas las secciones
- **WHEN** un ADMIN llama `GET /api/v1/auditoria/panel` sin parámetros
- **THEN** la respuesta incluye las cuatro secciones con datos del tenant completo

#### Scenario: Filtro por rango de fechas acota todas las secciones
- **WHEN** se especifica `fecha_desde=2026-01-01&fecha_hasta=2026-01-31`
- **THEN** todas las métricas y el log de acciones solo incluyen registros dentro del rango

#### Scenario: Filtro por materia_id acota todas las secciones
- **WHEN** se especifica `materia_id=<uuid>`
- **THEN** solo se muestran registros con ese `materia_id` en `audit_log`

#### Scenario: Filtro por usuario_id acota todas las secciones
- **WHEN** se especifica `usuario_id=<uuid>`
- **THEN** solo se muestran registros donde `actor_id` coincide con el uuid indicado

#### Scenario: Log de últimas acciones respeta el límite configurable
- **WHEN** se especifica `limite=50` en la query
- **THEN** la sección de log de últimas acciones devuelve como máximo 50 registros ordenados por `fecha_hora` descendente

#### Scenario: Log de últimas acciones usa defecto 200 si no se especifica límite
- **WHEN** no se especifica el parámetro `limite`
- **THEN** la sección de log devuelve hasta 200 registros

#### Scenario: Métricas acciones por día contienen fecha y conteo
- **WHEN** el panel devuelve la sección acciones_por_dia
- **THEN** cada elemento tiene `fecha` (DATE) y `total` (INTEGER ≥ 0)

#### Scenario: Métricas comunicaciones por docente contienen estado y conteo
- **WHEN** el panel devuelve la sección comunicaciones_por_docente
- **THEN** cada elemento tiene `actor_id`, `estado_comunicacion` y `total`

#### Scenario: Métricas interacciones por docente x materia
- **WHEN** el panel devuelve la sección interacciones_por_docente_materia
- **THEN** cada elemento tiene `actor_id`, `materia_id`, `accion` y `total`

### Requirement: Endpoint GET /api/v1/auditoria/log — log completo paginado
El sistema SHALL exponer `GET /api/v1/auditoria/log` que devuelva registros individuales de `audit_log` con paginación `offset`/`limit`. El límite máximo por página SHALL ser 500. Los filtros disponibles son: `fecha_desde`, `fecha_hasta`, `materia_id`, `usuario_id`, `accion`. La respuesta SHALL incluir el total de registros que coinciden con los filtros (para calcular páginas).

#### Scenario: Log completo sin filtros devuelve primera página
- **WHEN** un ADMIN llama `GET /api/v1/auditoria/log` sin parámetros
- **THEN** la respuesta contiene hasta 200 registros (defecto) ordenados por `fecha_hora` descendente y el campo `total` con el conteo total

#### Scenario: Paginación por offset
- **WHEN** se especifica `offset=200&limit=100`
- **THEN** la respuesta salta los primeros 200 registros y devuelve los siguientes 100

#### Scenario: Límite máximo de 500 por página
- **WHEN** se especifica `limit=1000`
- **THEN** el sistema devuelve como máximo 500 registros y no lanza error (aplica el cap silenciosamente)

#### Scenario: Filtro por acción
- **WHEN** se especifica `accion=CALIFICACIONES_IMPORTAR`
- **THEN** solo se devuelven registros con ese código de acción exacto

#### Scenario: Cada registro del log incluye los campos del AuditLog
- **WHEN** el log devuelve una entrada
- **THEN** incluye: `id`, `fecha_hora`, `actor_id`, `materia_id` (nullable), `accion`, `detalle` (nullable), `filas_afectadas`, `ip` (nullable), `user_agent` (nullable), `impersonado_id` (nullable)

### Requirement: Seed del permiso auditoria:ver
El sistema SHALL insertar el permiso `auditoria:ver` en la tabla `permisos` con `INSERT ... ON CONFLICT DO NOTHING` como parte del proceso de setup (migración o script de seed). Los roles ADMIN y COORDINADOR SHALL tener este permiso asignado por defecto.

#### Scenario: Permiso insertado en base limpia
- **WHEN** se aplica el seed sobre una base sin el permiso
- **THEN** el registro `{codigo: "auditoria:ver", descripcion: "Ver panel de auditoría y métricas"}` existe en la tabla `permisos`

#### Scenario: Seed es idempotente
- **WHEN** el seed se aplica dos veces sobre la misma base
- **THEN** no se produce error ni duplicado
