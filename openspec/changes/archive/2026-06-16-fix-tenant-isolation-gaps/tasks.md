## 1. Fix 1 — factura_service: acceso a Usuario vía UsuarioRepository (ALTO)

- [x] 1.1 Verificar que `UsuarioRepository` expone `get_by_id(id: UUID) -> Usuario | None` con scope de `tenant_id`; si no existe, agregarlo
- [x] 1.2 RED: Escribir test que verifique que `factura_service.crear()` retorna HTTP 422 cuando el `usuario_id` pertenece a otro tenant (actualmente `session.get()` lo encontraría igual)
- [x] 1.3 GREEN: Reemplazar `await self._session.get(Usuario, data.usuario_id)` en `backend/app/services/factura_service.py:68` por `await UsuarioRepository(self._session, self._tenant_id).get_by_id(data.usuario_id)`
- [x] 1.4 TRIANGULATE: Agregar test que confirma acceso exitoso cuando el usuario sí pertenece al tenant activo y es facturador
- [x] 1.5 REFACTOR: Verificar que no quedan otros `session.get(Usuario, ...)` en `factura_service.py`

## 2. Fix 2 — rol_repo: soft delete en RolPermiso y UsuarioRol (ALTO)

- [x] 2.1 Agregar columna `deleted_at: Mapped[datetime | None]` a los modelos `RolPermiso` y `UsuarioRol` en sus archivos de modelo respectivos
- [x] 2.2 Crear migración Alembic `fix_soft_delete_rol_permiso_usuario_rol`: `ALTER TABLE rol_permiso ADD COLUMN deleted_at TIMESTAMPTZ DEFAULT NULL` + ídem para `usuario_rol`; implementar upgrade y downgrade
- [x] 2.3 RED: Escribir test que verifique que `revocar_permiso()` ya NO emite hard delete y que el registro permanece en DB con `deleted_at IS NOT NULL`
- [x] 2.4 GREEN: Reemplazar `await self._session.delete(rp)` en `rol_repo.py:107` por `rp.deleted_at = datetime.now(timezone.utc)`
- [x] 2.5 RED: Escribir test que verifique que `desasignar_rol()` ya NO emite hard delete y el registro queda con `deleted_at IS NOT NULL`
- [x] 2.6 GREEN: Reemplazar `await self._session.delete(ur)` en `rol_repo.py:151` por `ur.deleted_at = datetime.now(timezone.utc)`
- [x] 2.7 Agregar filtro `WHERE deleted_at IS NULL` en todos los queries existentes de `RolPermiso` y `UsuarioRol` dentro de `rol_repo.py` (auditar TODOS los `select(RolPermiso)` y `select(UsuarioRol)` en el archivo)
- [x] 2.8 TRIANGULATE: Agregar test que verifica que `has_permiso()` retorna `False` después de `revocar_permiso()`, y que un registro con `deleted_at IS NULL` sí es reconocido por `has_permiso()`
- [x] 2.9 REFACTOR: Extraer `utcnow()` como helper si no existe; asegurar que los tests de migración (upgrade + downgrade) pasan

## 3. Fix 3 — equipo_service: lookups de Materia/Carrera/Cohorte vía repositories (MEDIO)

- [x] 3.1 Verificar que `MateriaRepository`, `CarreraRepository` y `CohorteRepository` exponen `get_by_id(id: UUID) -> T | None`; si alguno falta, agregarlo
- [x] 3.2 RED: Escribir test que verifique que `equipo_service._validar_contexto_existe()` retorna HTTP 404 cuando `materia_id` pertenece a otro tenant (actualmente el `session.get()` lo encontraría y el check de Python no fallaría si `tenant_id` coincide casualmente)
- [x] 3.3 GREEN: Reemplazar los tres bloques `session.get(Entidad, id) + check post-facto` en `backend/app/services/equipo_service.py:294-302` por llamadas a los repositories correspondientes con scope automático
- [x] 3.4 TRIANGULATE: Agregar test que verifica que `_validar_contexto_existe()` pasa cuando las tres entidades pertenecen al tenant activo, y falla con 404 cuando cualquiera de las tres pertenece a otro tenant
- [x] 3.5 REFACTOR: Eliminar los checks `if mat.tenant_id != self._tenant_id` — son redundantes cuando el repo aplica scope; confirmar que los tests pasan sin esos checks

## 4. Fix 4 — auth_service: filtro de tenant en query de UsuarioRol (MEDIO)

- [x] 4.1 Verificar si el modelo `UsuarioRol` tiene columna `tenant_id`; si sí, proceder con 4.2; si no, documentar alternativa (join vía Rol) y resolverla en 4.2
- [x] 4.2 RED: Escribir test que verifique que `get_me_profile()` NO retorna roles de otros tenants cuando el usuario tiene `UsuarioRol` entries para múltiples tenants
- [x] 4.3 GREEN: Agregar `UsuarioRol.tenant_id == usuario.tenant_id` al WHERE del query en `backend/app/services/auth_service.py:398-400` (o implementar alternativa documentada en 4.1)
- [x] 4.4 TRIANGULATE: Agregar test que verifica que el endpoint `GET /api/v1/auth/me` retorna roles vacíos cuando el usuario no tiene `UsuarioRol` en el tenant activo
- [x] 4.5 REFACTOR: Si el query se puede delegar a `RolRepository.get_roles_de_usuario()`, hacerlo; no es obligatorio pero es preferible para consistencia arquitectónica

## 5. Verificación transversal y cobertura

- [x] 5.1 Correr la suite completa de tests del backend; confirmar que la línea base (antes de los fixes) no tiene fallos pre-existentes no documentados
- [x] 5.2 Verificar cobertura de las líneas modificadas: cada fix debe tener al menos 2 escenarios de test (happy path + tenant incorrecto)
- [x] 5.3 Correr `alembic upgrade head` en DB de test; confirmar que la migración aplica sin errores y que `alembic downgrade -1` también funciona
- [x] 5.4 Auditar todos los archivos modificados contra las reglas duras del proyecto: no `session.get()` sin repo, no hard delete en entidades de dominio, `tenant_id` en todos los queries
