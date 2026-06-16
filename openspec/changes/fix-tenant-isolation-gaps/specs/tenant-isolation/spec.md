## ADDED Requirements

### Requirement: Todo acceso a entidades de dominio usa repository con scope de tenant
El sistema SHALL garantizar que ningún Service acceda a la base de datos directamente mediante `session.get()`, `session.execute()` o similar sin pasar por un Repository que aplique scope de `tenant_id`. Cada Repository SHALL filtrar por `tenant_id` automáticamente en todos los métodos `get_by_id`, `get_all`, y cualquier query de lectura.

#### Scenario: Acceso a Usuario pasa por UsuarioRepository con tenant scope
- **WHEN** `factura_service.crear()` recibe un `data.usuario_id`
- **THEN** el lookup se realiza vía `UsuarioRepository(session, tenant_id).get_by_id(data.usuario_id)`, retornando `None` si el usuario no pertenece al tenant activo, nunca exponiendo datos de otros tenants

#### Scenario: Acceso a Materia, Carrera y Cohorte en equipo_service usa repositorios
- **WHEN** `equipo_service._validar_contexto_existe()` valida que `materia_id`, `carrera_id` y `cohorte_id` existen
- **THEN** cada lookup usa el Repository correspondiente (`MateriaRepository`, `CarreraRepository`, `CohorteRepository`) con `tenant_id` del usuario autenticado; si el recurso no pertenece al tenant, devuelve `None` y el servicio levanta HTTP 404

#### Scenario: Un recurso de otro tenant es invisible, no un error de permisos
- **WHEN** un actor del tenant A solicita una entidad cuyo ID existe en la DB pero pertenece al tenant B
- **THEN** el Repository devuelve `None` (scope de tenant activo), el Service retorna HTTP 404, nunca HTTP 403 ni datos del tenant B

### Requirement: Aislamiento de roles por tenant en get_me_profile
El sistema SHALL garantizar que `get_me_profile()` solo retorne los roles del usuario que pertenecen al tenant del JWT activo. El query sobre `UsuarioRol` SHALL filtrar por `UsuarioRol.tenant_id == usuario.tenant_id` (o equivalente vía join a `Rol`).

#### Scenario: Roles de otro tenant no aparecen en /me
- **WHEN** un usuario tiene `UsuarioRol` entries para el tenant A y para el tenant B, y hace `GET /api/v1/auth/me` con un JWT del tenant A
- **THEN** la respuesta incluye solo los roles del tenant A; los roles del tenant B no aparecen en la lista `roles` ni en `permissions`

#### Scenario: Usuario sin roles en el tenant activo retorna listas vacías
- **WHEN** un usuario autenticado no tiene `UsuarioRol` vigentes para el tenant del JWT
- **THEN** `GET /api/v1/auth/me` retorna `roles: []` y `permissions: []` sin error
