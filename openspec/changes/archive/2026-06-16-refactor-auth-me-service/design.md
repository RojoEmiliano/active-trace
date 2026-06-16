# Design: refactor-auth-me-service

**Phase**: design | **Governance**: BAJO | **Status**: designed

---

## Architecture approach

Aplicar la Regla #11 al endpoint `GET /api/auth/me`. El patrón es idéntico al que ya usan todos los demás endpoints del mismo archivo: el router recibe la request, llama a una función del service, retorna el resultado como schema Pydantic.

No se introduce ningún patrón nuevo. El método nuevo en `auth_service.py` sigue el mismo estilo que `login()`, `logout()`, `refresh()`, etc.: acepta los parámetros de negocio (usuario, session), orquesta repositorios, y retorna datos o schemas.

**Decisión de diseño — qué retorna `get_me_profile`**:

Opciones:
1. Retornar `MeResponse` directamente desde el service.
2. Retornar un `dict` o un dataclass intermedio, y construir `MeResponse` en el router.

**Decisión: Opción 1 (retornar `MeResponse`)** — es más limpio y elimina código de construcción del router. El riesgo de circular import se verifica con un grep antes de implementar: `auth_service.py` ya importa de `app.schemas.auth` (línea 44: `from app.schemas.auth import Enroll2FAResponse, MfaChallengeResponse, MessageResponse, TokenPair`). Agregar `MeResponse` al mismo import es seguro.

---

## Component / data-flow map

```
GET /api/auth/me
  ↓
router/auth.py — me() endpoint
  └── ANTES: lógica de DB en router (viola R#11)
  └── DESPUÉS: delega a auth_service.get_me_profile(current_user, session)
                   ├── RolRepository(session, tenant_id).get_all()
                   ├── session.execute(select(UsuarioRol).where(...))  [aquí es legal — está en el service]
                   ├── filtra user_roles
                   └── rol_repo.get_permisos_efectivos(usuario_id)
              → retorna MeResponse
```

---

## Implementation details

### 1. `backend/app/services/auth_service.py`

Agregar al final del archivo (después de la función `reset`):

```python
async def get_me_profile(
    usuario: Usuario,
    session: AsyncSession,
) -> MeResponse:
    """Load the current user's roles and effective permissions.

    Called exclusively by GET /api/auth/me. Moved here from the router
    to comply with rule #11 (no direct DB access in routers).
    """
    from app.models.usuario_rol import UsuarioRol
    from app.repositories.rol_repo import RolRepository
    from sqlalchemy import select as _select

    rol_repo = RolRepository(session, usuario.tenant_id)

    # Load all roles for this tenant, then filter to the ones assigned to this user
    roles = await rol_repo.get_all()
    ur_result = await session.execute(
        _select(UsuarioRol).where(UsuarioRol.usuario_id == usuario.id)
    )
    user_rol_ids = {ur.rol_id for ur in ur_result.scalars().all()}
    user_roles = [r.nombre for r in roles if r.id in user_rol_ids]

    # Load effective permissions via RBAC
    permissions = await rol_repo.get_permisos_efectivos(usuario.id)

    return MeResponse(
        id=usuario.id,
        email=usuario.email,
        nombre=usuario.nombre,
        roles=user_roles,
        permissions=sorted(permissions),
    )
```

**Imports a agregar** en el bloque de imports de `auth_service.py`:
- `MeResponse` al import existente de `app.schemas.auth` (línea 44): agregar `MeResponse` a la lista.
- Los imports de `UsuarioRol`, `RolRepository`, y `_select` se mantienen como imports locales dentro de la función para evitar cualquier riesgo de circular import (patrón que ya usa el router en varios endpoints del mismo archivo).

### 2. `backend/app/api/v1/routers/auth.py` — endpoint `me`

**Reemplazar** el body del endpoint (líneas 185–211):

```python
# ANTES (19 líneas de lógica en el router)
async def me(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MeResponse:
    """Return the current user's profile, roles, and effective permissions."""
    from app.repositories.rol_repo import RolRepository
    rol_repo = RolRepository(session, current_user.tenant_id)
    roles = await rol_repo.get_all()
    from app.models.usuario_rol import UsuarioRol
    from sqlalchemy import select as _select
    ur_result = await session.execute(
        _select(UsuarioRol).where(UsuarioRol.usuario_id == current_user.id)
    )
    user_rol_ids = {ur.rol_id for ur in ur_result.scalars().all()}
    user_roles = [r.nombre for r in roles if r.id in user_rol_ids]
    permissions = await rol_repo.get_permisos_efectivos(current_user.id)
    return MeResponse(
        id=current_user.id,
        email=current_user.email,
        nombre=current_user.nombre,
        roles=user_roles,
        permissions=sorted(permissions),
    )

# DESPUÉS (3 líneas de lógica en el router)
async def me(
    current_user: Usuario = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MeResponse:
    """Return the current user's profile, roles, and effective permissions."""
    return await auth_service.get_me_profile(current_user, session)
```

Los imports locales que estaban dentro del body del endpoint (`from app.repositories.rol_repo import RolRepository`, `from app.models.usuario_rol import UsuarioRol`, `from sqlalchemy import select as _select`) se eliminan del router completamente — ahora viven en el service.

---

## Verification

```bash
# 1. Verificar que el router no tiene acceso directo a DB
grep -n "session.execute\|RolRepository\|UsuarioRol\|from sqlalchemy import select" \
  backend/app/api/v1/routers/auth.py
# → 0 matches

# 2. Verificar que el service tiene la función nueva
grep -n "get_me_profile" backend/app/services/auth_service.py
# → al menos 2 matches (definición + docstring)

# 3. Smoke import
cd backend && python -c "from app.api.v1.routers.auth import router; print('OK')"
cd backend && python -c "from app.services.auth_service import get_me_profile; print('OK')"

# 4. Tests
pytest backend/tests/ -v -k "me or auth" --tb=short
# → todos los tests de /me pasan sin cambios

# 5. Suite completa
pytest backend/tests/ -v --tb=short
# → mismo número de tests pasando que el baseline
```
