# Proposal: refactor-auth-me-service

**Change**: `refactor-auth-me-service`
**Type**: refactor
**Governance**: BAJO (refactor puro — misma lógica, sin cambio de comportamiento, tests existentes deben seguir pasando)
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

El endpoint `GET /api/auth/me` en `backend/app/api/v1/routers/auth.py` (líneas 182–211) viola la Regla #11 del proyecto: nunca acceso directo a DB desde Services, y nunca lógica de negocio en Routers.

El router actualmente:
1. Instancia `RolRepository` directamente.
2. Ejecuta un `session.execute(_select(UsuarioRol).where(...))` directamente en el router.
3. Filtra los roles del usuario en el router.
4. Llama a `rol_repo.get_permisos_efectivos()`.

Todo este código pertenece a la capa de servicio, no al router. El router debe limitarse a recibir la request HTTP, delegar al servicio, y retornar el response. La mezcla actual hace que el endpoint sea difícil de testear en aislamiento, que la lógica de permisos esté dispersa, y que cualquier cambio en cómo se cargan los roles requiera editar el router en lugar del servicio.

Este refactor mueve la lógica a un método nuevo `get_me_profile()` en `auth_service.py`. El endpoint queda como una delegación limpia de 3 líneas. El comportamiento observable (estructura del response, los mismos datos) permanece idéntico.

**Success looks like**:
- `GET /api/auth/me` retorna exactamente el mismo `MeResponse` que antes del refactor.
- El router `auth.py` no contiene ningún `session.execute()`, ningún import de `UsuarioRol`, ningún import de `select` (`_select`), ni ningún import de `RolRepository`.
- Existe un método `get_me_profile(usuario_id, tenant_id, session)` en `auth_service.py` (o `rbac_service.py`).
- `pytest backend/tests/` verde — todos los tests existentes del endpoint `/me` pasan sin cambios.

---

## 2. Scope

### Commit 1 — `refactor(auth): mover lógica de /me al service`

**`backend/app/services/auth_service.py`**:
- Agregar función `async def get_me_profile(usuario: Usuario, session: AsyncSession) -> dict` que encapsula la lógica actualmente en el router: instanciar `RolRepository`, ejecutar el select de `UsuarioRol`, filtrar roles, obtener permisos efectivos.
- Retornar un dict con `roles: list[str]` y `permissions: list[str]` (o directamente construir y retornar el `MeResponse` — decisión del implementador, ver design).

**`backend/app/api/v1/routers/auth.py`** (endpoint `GET /me`, líneas 182–211):
- Eliminar los imports locales de `RolRepository`, `UsuarioRol`, `select as _select`.
- Reemplazar el body del endpoint por una delegación al service: `profile = await auth_service.get_me_profile(current_user, session)` + construir y retornar `MeResponse`.
- El endpoint queda en ~5 líneas de código, sin acceso a DB.

---

## 3. Out of Scope

- No se cambia el schema `MeResponse` ni los campos que retorna.
- No se modifican los permisos RBAC ni cómo se calculan (la lógica de `get_permisos_efectivos` permanece en `RolRepository`).
- No se agrega caché para el endpoint `/me`.
- No se cambia el comportamiento del endpoint (mismos datos, mismo status code).
- No se mueve la lógica de impersonación del mismo archivo.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| El método nuevo en `auth_service.py` importa `RolRepository` y `UsuarioRol` — esto agrega dependencias al service. | Es el lugar correcto: un service puede depender de repositorios. El router NO debe depender de repositorios directamente. |
| Tests que mockean el router directamente (en lugar de testear el endpoint HTTP) podrían necesitar actualización. | Identificar si los tests de `/me` son de integración HTTP (TestClient) o de unit (mock service). Los tests de integración no necesitan cambios. Los de unit tests del router sí necesitarían actualizar sus mocks. |
| `get_me_profile` puede importar `MeResponse` desde `app.schemas.auth` — circular import potencial si `auth_service.py` ya importa schemas. | Verificar el import graph de `auth_service.py` antes de agregar el import de `MeResponse`. Si hay riesgo de circular, retornar un dict y construir el `MeResponse` en el router. |
