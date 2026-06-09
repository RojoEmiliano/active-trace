## 1. Extender modelo Usuario con campos de identidad y PII

- [x] 1.1 Agregar enum `UsuarioEstado` (Activo/Inactivo) en `backend/app/models/usuario.py`
- [x] 1.2 Agregar campos de identidad a clase `Usuario`: `nombre`, `apellidos` (String 200, nullable), `banco`, `regional`, `legajo`, `legajo_profesional` (String, nullable), `facturador` (Boolean, default False), `estado` (UsuarioEstado, default Activo)
- [x] 1.3 Agregar campos PII a clase `Usuario`: `dni`, `cuil`, `cbu`, `alias_cbu` (EncryptedString, nullable)
- [x] 1.4 Actualizar `backend/app/models/__init__.py` con exports de `UsuarioEstado`

## 2. Crear modelo Asignacion

- [x] 2.1 Crear `backend/app/models/asignacion.py` con clase `Asignacion` (hereda Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, SoftDeleteMixin)
- [x] 2.2 Agregar campos: `usuario_id` (FK usuarios.id), `rol_id` (FK roles.id), `materia_id` (FK materia.id, nullable), `carrera_id` (FK carrera.id, nullable), `cohorte_id` (FK cohorte.id, nullable)
- [x] 2.3 Agregar campos: `comisiones` (ARRAY(String), default=[]), `responsable_id` (FK usuarios.id, nullable), `desde` (Date, not null), `hasta` (Date, nullable)
- [x] 2.4 Implementar propiedad `estado_vigencia` como `@property` Python: `"Vigente"` si `desde <= date.today() <= hasta` (o hasta es None), `"Vencida"` si `hasta < date.today()`
- [x] 2.5 Agregar índices: `(tenant_id, usuario_id)`, `(tenant_id, rol_id)`, `(tenant_id, materia_id)` en `__table_args__`
- [x] 2.6 Actualizar `backend/app/models/__init__.py` con imports/exports de `Asignacion`

## 3. Migración 006

- [x] 3.1 Crear `backend/alembic/versions/006_usuarios_y_asignaciones.py` con `revision = 'a3c7f1e8d02b'`, `down_revision = 'e5f2b8c1d94a'`
- [x] 3.2 Implementar `upgrade()`: ALTER TABLE usuarios ADD COLUMN nombre, apellidos, dni, cuil, cbu, alias_cbu, banco, regional, legajo, legajo_profesional, facturador, estado + enum usuario_estado
- [x] 3.3 Implementar `upgrade()`: CREATE TABLE asignaciones con todos los campos, FKs, e índices
- [x] 3.4 Implementar seed en `upgrade()`: INSERT INTO asignaciones los registros de usuario_roles existentes (admin re-seed) con `desde = CURRENT_TIMESTAMP, hasta = NULL`
- [x] 3.5 Implementar seed en `upgrade()`: INSERT INTO permisos ON CONFLICT DO NOTHING: `usuarios:gestionar`, `equipos:asignar`
- [x] 3.6 Implementar seed en `upgrade()`: INSERT INTO rol_permisos ON CONFLICT DO NOTHING: ADMIN → usuarios:gestionar, ADMIN + COORDINADOR → equipos:asignar (todos los tenants)
- [x] 3.7 Implementar `downgrade()`: DROP TABLE asignaciones, ALTER TABLE usuarios DROP COLUMNs nuevas, DROP tipo usuario_estado, DELETE permisos seeded

## 4. Schemas Pydantic

- [x] 4.1 Crear `backend/app/schemas/usuario.py`: `UsuarioCreate` (nombre, apellidos, email obligatorios; PII opcional), `UsuarioUpdate` (todos opcionales), `UsuarioRead` con `ConfigDict(from_attributes=True, extra='forbid')`
- [x] 4.2 Crear `backend/app/schemas/asignacion.py`: `AsignacionCreate` (usuario_id, rol_id, desde obligatorios; contexto opcional), `AsignacionUpdate`, `AsignacionRead` con `estado_vigencia` incluido
- [x] 4.3 Verificar que campos PII en `UsuarioRead` devuelven plaintext (la desencriptación es transparente por el TypeDecorator)
- [x] 4.4 Verificar `extra='forbid'` en todos los schemas

## 5. Repositorios

- [x] 5.1 Crear `backend/app/repositories/usuario_repo.py` extendiendo `BaseRepository[Usuario]`; implementar `get_by_email_hash(hash)` y `list_by_estado(estado=None)`; método `update(usuario, cambios)`
- [x] 5.2 Crear `backend/app/repositories/asignacion_repo.py` extendiendo `BaseRepository[Asignacion]`; implementar `list_vigentes(usuario_id=None)` (filtra `desde <= now <= hasta`), `list_by_usuario(usuario_id)`, `list_by_filtro(rol_id=None, materia_id=None, vigentes_only=False)`

## 6. Actualizar RBAC — `get_permisos_efectivos` usa `Asignacion`

- [x] 6.1 Leer `backend/app/core/permissions.py` completo para entender la implementación actual de `get_permisos_efectivos`
- [x] 6.2 Actualizar `get_permisos_efectivos` para hacer JOIN `asignaciones → roles → rol_permisos → permisos` filtrando por vigencia (`desde <= now AND (hasta IS NULL OR hasta >= now)`) en lugar de usar `usuario_roles`
- [x] 6.3 Verificar que los tests existentes de RBAC (safety net) pasan después del cambio

## 7. Servicios

- [x] 7.1 Crear `backend/app/services/usuario_service.py` con métodos `crear(body, actor_id)`: verifica unicidad por email_hash → 409; cifra PII transparentemente vía TypeDecorator; audit USUARIO_CREAR; `obtener(usuario_id)`; `listar(estado=None)`; `actualizar(usuario_id, body, actor_id)`: audit USUARIO_MODIFICAR
- [x] 7.2 Crear `backend/app/services/asignacion_service.py` con métodos `crear(body, actor_id)`: verifica que usuario y rol existen → 404; audit ASIGNACION_CREAR; `obtener(asignacion_id)`; `listar(filtros)`; `actualizar(asignacion_id, body, actor_id)`: audit ASIGNACION_MODIFICAR

## 8. Routers

- [x] 8.1 Crear `backend/app/api/v1/routers/admin/usuarios.py`: `POST /api/v1/admin/usuarios/` (201), `GET /` (200), `GET /{id}` (200), `PATCH /{id}` (200) — todos con `require_permission("usuarios:gestionar")`
- [x] 8.2 Crear `backend/app/api/v1/routers/asignaciones.py`: `POST /api/v1/asignaciones/` (201), `GET /` (200), `GET /{id}` (200), `PATCH /{id}` (200) — todos con `require_permission("equipos:asignar")`
- [x] 8.3 Registrar ambos routers en `backend/app/main.py` en `_register_routers()`

## 9. Tests

- [x] 9.1 Crear `tests/models/test_usuario_model.py`: campos nuevos presentes, UsuarioEstado enum, PII almacenada cifrada (verify EncryptedString round-trip)
- [x] 9.2 Crear `tests/models/test_asignacion_model.py`: creación, `estado_vigencia` Vigente/Vencida por fechas (≥2 casos), comisiones como ARRAY
- [x] 9.3 Crear `tests/repositories/test_usuario_repo.py`: get_by_email_hash, list_by_estado, update; aislamiento multi-tenant
- [x] 9.4 Crear `tests/repositories/test_asignacion_repo.py`: list_vigentes filtra por fecha, list_by_usuario, filtros combinados
- [x] 9.5 Crear `tests/core/test_rbac_con_asignacion.py`: safety net primero (tests RBAC existentes pasan); luego tests de vigencia temporal (vencida → 403, vigente → pasa)
- [x] 9.6 Crear `tests/services/test_usuario_service.py`: 409 por email duplicado, PII no en logs, audit USUARIO_CREAR/MODIFICAR; multi-tenant (same email OK)
- [x] 9.7 Crear `tests/services/test_asignacion_service.py`: 404 si usuario inexistente, 404 si rol inexistente, audit ASIGNACION_CREAR; estado_vigencia derivado
- [x] 9.8 Crear `tests/routers/test_usuarios_router.py`: E2E 201/200/403/404/409; aislamiento multi-tenant; PII no expuesta en logs
- [x] 9.9 Crear `tests/routers/test_asignaciones_router.py`: E2E 201/200/403/404; vigencia en respuesta; COORDINADOR puede crear asignaciones; aislamiento multi-tenant

## 10. Verificación final

- [x] 10.1 Ejecutar suite completa de tests: `pytest backend/ -x --tb=short`
- [x] 10.2 Verificar cobertura ≥80% líneas, ≥90% reglas de negocio con `pytest --cov=app`
- [x] 10.3 Confirmar que los tests de RBAC pre-existentes (C-04) siguen pasando
