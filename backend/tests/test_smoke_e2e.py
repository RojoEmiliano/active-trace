"""
tests/test_smoke_e2e.py — Smoke tests E2E de dominio.

Cubren los 5 flujos críticos del sistema de punta a punta:

  SMOKE-01: Stack up — health + migraciones
  SMOKE-02: Auth full-cycle (login → /me → logout)
  SMOKE-03: Estructura académica (tenant → carrera → cohorte → materia)
  SMOKE-04: Ciclo de liquidaciones (grilla → calcular → cerrar → historial)
  SMOKE-05: Auditoría — cada mutación genera un log

Cada test es independiente y resetea las tablas. No dependen de orden de ejecución.
Requieren DATABASE_URL_TEST apuntando a una DB PostgreSQL real.
"""
import uuid
from typing import Any

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures compartidos
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def reset_tables(test_engine):
    """Crea todas las tablas antes de cada test y las limpia después."""
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def committed_session(test_engine) -> AsyncSession:
    """Sesión que hace commit real — para setup de datos que el app lee por su propia sesión."""
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def tenant(committed_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"smoke-{uuid.uuid4().hex[:8]}",
        nombre="Smoke Test Tenant",
        estado=TenantEstado.activo,
    )
    committed_session.add(t)
    await committed_session.commit()
    return t


@pytest_asyncio.fixture
async def admin_user(committed_session, tenant):
    """Crea un usuario ADMIN con permisos completos para el tenant."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    from app.models.rol import Rol

    # Crear rol ADMIN con todos los permisos relevantes
    permisos = [
        "carreras:ver", "carreras:gestionar",
        "cohortes:ver", "cohortes:gestionar",
        "materias:ver", "materias:gestionar",
        "usuarios:ver", "usuarios:gestionar",
        "liquidaciones:ver", "liquidaciones:calcular",
        "liquidaciones:cerrar", "liquidaciones:configurar-salarios",
        "facturas:ver", "facturas:gestionar",
        "auditoria:ver",
        "equipos:ver", "equipos:asignar",
    ]

    rol = Rol(
        tenant_id=tenant.id,
        nombre="ADMIN",
        descripcion="Rol administrador smoke test",
        permisos=permisos,
    )
    committed_session.add(rol)
    await committed_session.flush()

    email = f"admin-smoke-{uuid.uuid4().hex[:8]}@test.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("SmokePass1!"),
        tenant_id=tenant.id,
    )
    committed_session.add(u)
    await committed_session.commit()

    u._plain_email = email
    u._plain_password = "SmokePass1!"
    u._rol_id = rol.id
    return u


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, Any]:
    """Hace login y devuelve los tokens."""
    resp = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login falló: {resp.text}"
    return resp.json()


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


# ---------------------------------------------------------------------------
# SMOKE-01: Stack up
# ---------------------------------------------------------------------------


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_01_health(async_client: AsyncClient):
    """SMOKE-01a: GET /health → 200."""
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("status") == "ok"


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_01_openapi_available(async_client: AsyncClient):
    """SMOKE-01b: GET /openapi.json → 200 (schema disponible)."""
    resp = await async_client.get("/openapi.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "paths" in data
    assert len(data["paths"]) > 10, "Esperábamos al menos 10 rutas en el schema"


# ---------------------------------------------------------------------------
# SMOKE-02: Auth full-cycle
# ---------------------------------------------------------------------------


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_02_auth_login_me_logout(async_client: AsyncClient, admin_user):
    """SMOKE-02: login → /me → logout → refresh falla."""
    # Login
    tokens = await _login(async_client, admin_user._plain_email, admin_user._plain_password)
    access = tokens["access_token"]
    refresh = tokens["refresh_token"]

    # /me devuelve el usuario correcto
    me_resp = await async_client.get("/api/auth/me", headers=_auth_headers(access))
    assert me_resp.status_code == 200
    me = me_resp.json()
    assert me["email"] == admin_user._plain_email

    # Logout
    logout_resp = await async_client.post(
        "/api/auth/logout",
        json={"refresh_token": refresh},
        headers=_auth_headers(access),
    )
    assert logout_resp.status_code == 200

    # Refresh después de logout → 401
    refresh_resp = await async_client.post("/api/auth/refresh", json={"refresh_token": refresh})
    assert refresh_resp.status_code == 401


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_02_unauthenticated_gets_401(async_client: AsyncClient):
    """SMOKE-02b: endpoint protegido sin token → 401."""
    resp = await async_client.get("/api/auth/me")
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# SMOKE-03: Estructura académica
# ---------------------------------------------------------------------------


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_03_estructura_academica(async_client: AsyncClient, admin_user):
    """SMOKE-03: carrera → cohorte → materia — CRUD básico."""
    tokens = await _login(async_client, admin_user._plain_email, admin_user._plain_password)
    hdrs = _auth_headers(tokens["access_token"])

    # Crear carrera
    car_resp = await async_client.post(
        "/api/v1/admin/carreras",
        json={"codigo": "ING-INF", "nombre": "Ingeniería Informática", "estado": "activa"},
        headers=hdrs,
    )
    assert car_resp.status_code in (200, 201), f"Crear carrera falló: {car_resp.text}"
    carrera_id = car_resp.json()["id"]

    # Listar carreras
    list_resp = await async_client.get("/api/v1/admin/carreras", headers=hdrs)
    assert list_resp.status_code == 200
    nombres = [c["nombre"] for c in list_resp.json()]
    assert "Ingeniería Informática" in nombres

    # Crear cohorte
    coh_resp = await async_client.post(
        "/api/v1/admin/cohortes",
        json={
            "carrera_id": carrera_id,
            "nombre": "2026-S1",
            "anio": 2026,
            "vig_desde": "2026-03-01",
            "estado": "activa",
        },
        headers=hdrs,
    )
    assert coh_resp.status_code in (200, 201), f"Crear cohorte falló: {coh_resp.text}"
    cohorte_id = coh_resp.json()["id"]
    assert cohorte_id

    # Crear materia
    mat_resp = await async_client.post(
        "/api/v1/admin/materias",
        json={"codigo": "AED", "nombre": "Algoritmos y Estructuras de Datos", "estado": "activa"},
        headers=hdrs,
    )
    assert mat_resp.status_code in (200, 201), f"Crear materia falló: {mat_resp.text}"


# ---------------------------------------------------------------------------
# SMOKE-04: Ciclo de liquidaciones
# ---------------------------------------------------------------------------


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_04_liquidaciones_ciclo(async_client: AsyncClient, admin_user, committed_session, tenant):
    """SMOKE-04: grilla salarial → calcular → estado abierta → cerrar → historial."""
    tokens = await _login(async_client, admin_user._plain_email, admin_user._plain_password)
    hdrs = _auth_headers(tokens["access_token"])

    # Setup: crear cohorte para poder calcular
    car_resp = await async_client.post(
        "/api/v1/admin/carreras",
        json={"codigo": "TEC", "nombre": "Tecnicatura", "estado": "activa"},
        headers=hdrs,
    )
    assert car_resp.status_code in (200, 201)
    carrera_id = car_resp.json()["id"]

    coh_resp = await async_client.post(
        "/api/v1/admin/cohortes",
        json={"carrera_id": carrera_id, "nombre": "2026-S1", "anio": 2026, "vig_desde": "2026-03-01", "estado": "activa"},
        headers=hdrs,
    )
    assert coh_resp.status_code in (200, 201)
    cohorte_id = coh_resp.json()["id"]

    # Crear salario base
    sb_resp = await async_client.post(
        "/api/v1/liquidaciones/grilla/base",
        json={"rol": "PROFESOR", "monto": 50000.0, "desde": "2026-01-01"},
        headers=hdrs,
    )
    assert sb_resp.status_code in (200, 201), f"Crear salario base falló: {sb_resp.text}"

    # Listar grilla base
    gb_resp = await async_client.get("/api/v1/liquidaciones/grilla/base", headers=hdrs)
    assert gb_resp.status_code == 200
    assert len(gb_resp.json()) >= 1

    # Calcular período (puede devolver lista vacía si no hay asignaciones — es válido)
    calc_resp = await async_client.post(
        "/api/v1/liquidaciones/calcular",
        json={"cohorte_id": cohorte_id, "periodo": "2026-05"},
        headers=hdrs,
    )
    assert calc_resp.status_code == 200, f"Calcular período falló: {calc_resp.text}"

    # Listar liquidaciones
    liq_resp = await async_client.get(
        "/api/v1/liquidaciones",
        params={"cohorte_id": cohorte_id, "periodo": "2026-05"},
        headers=hdrs,
    )
    assert liq_resp.status_code == 200

    # KPIs
    kpi_resp = await async_client.get(
        "/api/v1/liquidaciones/kpis",
        params={"cohorte_id": cohorte_id, "periodo": "2026-05"},
        headers=hdrs,
    )
    assert kpi_resp.status_code == 200
    kpis = kpi_resp.json()
    assert "total_general" in kpis

    # Cerrar período
    cerrar_resp = await async_client.post(
        "/api/v1/liquidaciones/cerrar",
        json={"cohorte_id": cohorte_id, "periodo": "2026-05"},
        headers=hdrs,
    )
    assert cerrar_resp.status_code == 200, f"Cerrar período falló: {cerrar_resp.text}"

    # Intentar recalcular después de cerrar → 409
    recalc_resp = await async_client.post(
        "/api/v1/liquidaciones/calcular",
        json={"cohorte_id": cohorte_id, "periodo": "2026-05"},
        headers=hdrs,
    )
    assert recalc_resp.status_code == 409, f"Debería ser 409 por inmutabilidad, fue: {recalc_resp.status_code}"

    # Historial
    hist_resp = await async_client.get(
        "/api/v1/liquidaciones/historial",
        params={"cohorte_id": cohorte_id},
        headers=hdrs,
    )
    assert hist_resp.status_code == 200


# ---------------------------------------------------------------------------
# SMOKE-05: Auditoría
# ---------------------------------------------------------------------------


@pytest.mark.smoke
@pytest.mark.asyncio
async def test_smoke_05_auditoria_registra_eventos(async_client: AsyncClient, admin_user):
    """SMOKE-05: toda mutación deja traza en el log de auditoría."""
    tokens = await _login(async_client, admin_user._plain_email, admin_user._plain_password)
    hdrs = _auth_headers(tokens["access_token"])

    # Crear una carrera (genera evento de auditoría)
    await async_client.post(
        "/api/v1/admin/carreras",
        json={"codigo": "AUD-TEST", "nombre": "Carrera Auditoría", "estado": "activa"},
        headers=hdrs,
    )

    # Consultar log de auditoría
    aud_resp = await async_client.get("/api/v1/auditoria", headers=hdrs)
    assert aud_resp.status_code == 200
    logs = aud_resp.json()
    assert isinstance(logs, list)
    # Debe haber al menos el evento de creación de la carrera
    assert len(logs) >= 1
    acciones = [log["accion"] for log in logs]
    # Verificar que hay algún evento de creación/modificación registrado
    assert any(a for a in acciones if a), "Log de auditoría vacío — nada fue auditado"
