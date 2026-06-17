## MODIFIED Requirements

### Requirement: Extensión del modelo Usuario con campos de identidad
El sistema SHALL extender la entidad `Usuario` (existente desde C-03) con los campos de identidad y perfil del dominio. Los campos PII (`dni`, `cuil`, `cbu`, `alias_cbu`) SHALL almacenarse cifrados con AES-256 GCM (`EncryptedString`). El campo `estado` SHALL controlar si el usuario puede autenticarse (`Activo`) o está inhabilitado (`Inactivo`). Los campos de identidad son opcionales en la DB (nullable) para compatibilidad con cuentas técnicas existentes. El acceso a `Usuario` desde cualquier Service que deba validar o leer un usuario externo (como `FacturaService`) SHALL realizarse mediante `UsuarioRepository` con scope de `tenant_id`, nunca mediante `session.get(Usuario, id)` directo.

#### Scenario: Crear usuario con todos los campos de identidad
- **WHEN** un ADMIN hace `POST /api/v1/admin/usuarios` con nombre, apellidos, email, dni, cuil, legajo y facturador
- **THEN** el sistema retorna HTTP 201 con el usuario creado en estado `Activo`, los campos PII son retornados en plaintext por la API (desencriptados) y registra `USUARIO_CREAR` en `audit_log`

#### Scenario: Email duplicado en el mismo tenant retorna 409
- **WHEN** ya existe un usuario con el mismo email en el tenant
- **AND** un ADMIN intenta crear otro usuario con ese email
- **THEN** el sistema retorna HTTP 409

#### Scenario: Email duplicado en otro tenant es válido
- **WHEN** existe un usuario con `email = "x@example.com"` en el tenant A
- **AND** un ADMIN del tenant B crea un usuario con el mismo email
- **THEN** el sistema retorna HTTP 201 — la unicidad es por tenant

#### Scenario: Desactivar usuario
- **WHEN** un ADMIN hace `PATCH /api/v1/admin/usuarios/{id}` con `{ "estado": "Inactivo" }`
- **THEN** el sistema retorna HTTP 200, el usuario queda `Inactivo` y registra `USUARIO_MODIFICAR` en `audit_log`

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `usuarios:gestionar` hace cualquier request a `/api/v1/admin/usuarios`
- **THEN** el sistema retorna HTTP 403

#### Scenario: Aislamiento multi-tenant en listado
- **WHEN** un ADMIN del tenant A hace `GET /api/v1/admin/usuarios`
- **THEN** el sistema retorna solo los usuarios del tenant A

#### Scenario: PII no expuesta en logs ni respuestas intermedias
- **WHEN** se crea o modifica un usuario con campos PII
- **THEN** los valores de `dni`, `cuil`, `cbu`, `alias_cbu` no aparecen en texto plano en ningún log de aplicación ni en el campo `detalle` del audit_log

#### Scenario: FacturaService valida usuario facturador dentro del tenant activo
- **WHEN** `factura_service.crear()` recibe un `usuario_id`
- **THEN** el lookup se realiza vía `UsuarioRepository(session, tenant_id).get_by_id(usuario_id)`; si el usuario no existe en el tenant activo, retorna HTTP 422; si existe pero `facturador = False`, retorna HTTP 403; nunca accede a usuarios de otros tenants
