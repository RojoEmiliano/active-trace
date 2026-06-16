# Tasks: refactor-auth-me-service

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | 25–35 |
| Suggested split | Single PR |
| Chained PRs | No |

---

## Phase 1: Safety Net

- [x] 1.1 Correr los tests de auth: `pytest backend/tests/ -v -k "auth or me" --tb=short`. Capturar el número de tests pasando como baseline.
- [x] 1.2 Si hay algún test del endpoint `/me` que falla ANTES del refactor, reportar como pre-existing failure y NO continuar.
- [x] 1.3 Leer `backend/app/services/auth_service.py` líneas 1–50 para confirmar los imports actuales de `app.schemas.auth` — verificar que `MeResponse` se puede agregar a ese import sin circular dependency.

## Phase 2: Test RED (Strict TDD)

- [x] 2.1 Escribir test RED que verifica que `auth_service.get_me_profile(usuario, session)` existe y retorna un `MeResponse` con los campos correctos. Antes de implementar, el test falla con `AttributeError: module 'app.services.auth_service' has no attribute 'get_me_profile'`.
- [x] 2.2 Documentar que el test falla con el error esperado.

## Phase 3: Service — `get_me_profile` (GREEN)

- [x] 3.1 En `backend/app/services/auth_service.py`: agregar `MeResponse` al import existente de `app.schemas.auth` (línea ~44).
- [x] 3.2 Agregar la función `async def get_me_profile(usuario: Usuario, session: AsyncSession) -> MeResponse` al final del archivo.
- [x] 3.3 La función debe contener exactamente la misma lógica que estaba en el router (copiar y adaptar):
  - Import local de `RolRepository` y `UsuarioRol` (patrón del archivo existente).
  - Instanciar `RolRepository(session, usuario.tenant_id)`.
  - Ejecutar `select(UsuarioRol).where(UsuarioRol.usuario_id == usuario.id)`.
  - Filtrar `user_roles`.
  - Llamar a `rol_repo.get_permisos_efectivos(usuario.id)`.
  - Retornar `MeResponse(id=..., email=..., nombre=..., roles=..., permissions=...)`.
- [x] 3.4 Correr el test RED → ahora debe pasar (GREEN).

## Phase 4: Router — eliminar lógica (GREEN → TRIANGULATE)

- [x] 4.1 En `backend/app/api/v1/routers/auth.py`, en el endpoint `GET /me` (función `me`, líneas ~185–211):
  - Eliminar los imports locales dentro del body: `from app.repositories.rol_repo import RolRepository`, `from app.models.usuario_rol import UsuarioRol`, `from sqlalchemy import select as _select`.
  - Reemplazar todo el body por: `return await auth_service.get_me_profile(current_user, session)`.
- [x] 4.2 Verificar que el endpoint sigue recibiendo `session: AsyncSession = Depends(get_db)` — lo necesita para pasarlo al service.
- [x] 4.3 Correr el test del endpoint HTTP (integración): `pytest backend/tests/ -v -k "me" --tb=short` → todos GREEN.

## Phase 5: Triangulación

- [x] 5.1 Agregar un segundo test case para `get_me_profile`: usuario sin roles asignados → `MeResponse.roles == []` y `MeResponse.permissions == []`.
- [x] 5.2 Correr ambos tests → ambos GREEN.

## Phase 6: Refactor

- [x] 6.1 Verificar que la función `get_me_profile` en el service tiene docstring claro que menciona que fue movida del router (por trazabilidad).
- [x] 6.2 Verificar que los imports locales dentro de `get_me_profile` siguen el patrón existente del archivo (otros métodos del service también tienen imports locales para evitar circulares).

## Verification

- [x] V.1 `grep -n "session.execute\|RolRepository\|UsuarioRol\|from sqlalchemy import select" backend/app/api/v1/routers/auth.py` → 0 matches.
- [x] V.2 `grep -n "get_me_profile" backend/app/services/auth_service.py` → al menos 1 match (definición).
- [x] V.3 `cd backend && python -c "from app.services.auth_service import get_me_profile; print('OK')"` → exit 0.
- [x] V.4 `pytest backend/tests/ -v -k "auth or me" --tb=short` → mismo N de tests que el baseline, todos pasando.
- [x] V.5 `pytest backend/tests/ -v --tb=short` → suite completa verde.
