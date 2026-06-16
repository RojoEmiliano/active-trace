# Design: tests-monitores-router

**Phase**: design | **Governance**: BAJO | **Status**: designed

---

## Architecture approach

El archivo de test sigue el patrón establecido en `backend/tests/test_analisis_router.py`: DB efímera con `test_engine` (fixture de conftest), fixtures de setup/teardown por test con `all_tables` (drop + create), cliente HTTP async con `ASGITransport` de HTTPX, helper `_make_user_con_permiso` que crea un usuario con rol+permiso en la DB de test.

Los tests son de integración HTTP: llaman al endpoint real con la app FastAPI completa, con DB de test real (no mocks). Esto valida el contrato de la API incluyendo el middleware de autenticación y el guard `require_permission`.

---

## Component / data-flow map

```
test_monitor_general_sin_permiso
  → POST /api/v1/auth/login (usuario sin permiso)
  → GET /api/v1/monitores/general
  → assert 403

test_monitor_general_con_permiso_y_rol_coordinador
  → POST /api/v1/auth/login (usuario con atrasados:ver + rol COORDINADOR)
  → GET /api/v1/monitores/general
  → assert 200, response es list

test_monitor_general_con_permiso_sin_rol_coordinador
  → POST /api/v1/auth/login (usuario con atrasados:ver pero rol TUTOR)
  → GET /api/v1/monitores/general
  → assert 403 (el Service eleva 403 si no es COORDINADOR/ADMIN)

test_monitor_seguimiento_sin_permiso
  → POST /api/v1/auth/login (usuario sin permiso)
  → GET /api/v1/monitores/seguimiento
  → assert 403

test_monitor_seguimiento_con_permiso
  → POST /api/v1/auth/login (usuario con atrasados:ver)
  → GET /api/v1/monitores/seguimiento
  → assert 200, response es list

test_monitor_aislamiento_tenant
  → Crear tenant A y tenant B con datos separados
  → Usuario de tenant A con atrasados:ver
  → GET /api/v1/monitores/general (como usuario de tenant A)
  → assert que la response no contiene alumnos de tenant B
```

---

## Implementation details

### Estructura del archivo `backend/tests/test_monitores_router.py`

```python
"""
tests/test_monitores_router.py — Tests de integración para /api/v1/monitores (C-11).

Valida:
  - sin permiso → 403
  - con permiso atrasados:ver → 200
  - /general requiere rol COORDINADOR/ADMIN en Service → 403 para TUTOR
  - aislamiento de tenant: usuario de tenant A no ve datos de tenant B
"""
pytestmark = pytest.mark.integration
```

### Fixtures compartidas

Copiar `_drop_all_clean`, `all_tables`, `db_session`, `tenant` de `test_analisis_router.py` — son idénticos.

### Helper `_make_user_coordinador`

Además del helper genérico de permiso, crear un helper que crea un usuario con:
1. Permiso `atrasados:ver`.
2. Un `Rol` cuyo nombre es `"COORDINADOR"` (mayúsculas, para que el Service lo detecte via `rol_nombre.upper() == "COORDINADOR"`).
3. Una `Asignacion` vigente que vincula al usuario con ese rol.

El nombre del rol importa porque `MonitorService.get_monitor_general()` verifica el rol del usuario en sesión.

### Helper `_make_user_tutor_con_permiso`

Usuario con permiso `atrasados:ver` pero con rol `"TUTOR"`. Sirve para probar que `/general` devuelve 403 para roles no COORDINADOR/ADMIN.

### Helper `_get_token`

```python
async def _get_token(client, email: str, password: str = "P!") -> str:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
```

### Tests principales

```python
@pytest.mark.asyncio
async def test_monitor_general_sin_permiso(all_tables, db_session, tenant, test_engine):
    user = await _make_user_sin_permiso(db_session, tenant)
    async with AsyncClient(...) as client:
        token = await _get_token(client, user.email)
        resp = await client.get("/api/v1/monitores/general",
                                headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403

@pytest.mark.asyncio
async def test_monitor_general_con_permiso_y_rol_coordinador(all_tables, db_session, tenant, test_engine):
    user = await _make_user_coordinador(db_session, tenant)
    async with AsyncClient(...) as client:
        token = await _get_token(client, user.email)
        resp = await client.get("/api/v1/monitores/general",
                                headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

@pytest.mark.asyncio
async def test_monitor_general_con_permiso_pero_rol_tutor_es_403(all_tables, db_session, tenant, test_engine):
    user = await _make_user_tutor_con_permiso(db_session, tenant)
    async with AsyncClient(...) as client:
        token = await _get_token(client, user.email)
        resp = await client.get("/api/v1/monitores/general",
                                headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403

@pytest.mark.asyncio
async def test_monitor_seguimiento_sin_permiso(all_tables, db_session, tenant, test_engine):
    user = await _make_user_sin_permiso(db_session, tenant)
    async with AsyncClient(...) as client:
        token = await _get_token(client, user.email)
        resp = await client.get("/api/v1/monitores/seguimiento",
                                headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403

@pytest.mark.asyncio
async def test_monitor_seguimiento_con_permiso(all_tables, db_session, tenant, test_engine):
    user = await _make_user_coordinador(db_session, tenant)
    async with AsyncClient(...) as client:
        token = await _get_token(client, user.email)
        resp = await client.get("/api/v1/monitores/seguimiento",
                                headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

@pytest.mark.asyncio
async def test_monitor_seguimiento_filtro_fecha_desde(all_tables, db_session, tenant, test_engine):
    user = await _make_user_coordinador(db_session, tenant)
    async with AsyncClient(...) as client:
        token = await _get_token(client, user.email)
        resp = await client.get(
            "/api/v1/monitores/seguimiento",
            params={"fecha_desde": "2025-01-01", "fecha_hasta": "2025-12-31"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 200

@pytest.mark.asyncio
async def test_monitor_aislamiento_tenant(all_tables, db_session, test_engine):
    # Crear dos tenants
    # Crear datos en tenant B
    # Loguearse como usuario de tenant A
    # Verificar que /monitores/general no devuelve datos de tenant B
    ...
```

---

## Verification

```bash
# Ejecutar solo el nuevo archivo
pytest backend/tests/test_monitores_router.py -v --tb=short

# Suite completa con cobertura
pytest backend/ --cov=app --cov-report=term-missing -q

# Verificar cobertura específica del router de monitores
pytest backend/ --cov=app/api/v1/routers/monitores --cov-report=term-missing -q
```
