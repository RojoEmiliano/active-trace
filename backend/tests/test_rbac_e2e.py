"""
tests/test_rbac_e2e.py — E2E tests de flujo completo RBAC (C-04).

Prueba el flujo de extremo a extremo:
  - ALUMNO no puede acceder a endpoint de calificaciones:importar → 403
  - PROFESOR puede acceder a endpoint de calificaciones:importar → 200
  - Usuario con dos roles tiene la unión de permisos
  - ADMIN puede crear rol custom, asignarle permisos y el usuario los ejerce
  - Desasignar permiso deja de otorgar acceso
  - Semántica (propio): guard pasa; Service filtra por ownership (simulado)
"""
import uuid

import pytest
import pytest_asyncio
from fastapi import Depends, FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def ensure_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"e2e-rbac-{uuid.uuid4().hex[:8]}",
        nombre="E2E RBAC Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.commit()
    return t


def _make_app(test_engine: object) -> FastAPI:
    """App mínima con endpoints de calificaciones:importar y equipos:asignar."""
    from app.core.database import get_db
    from app.core.permissions import require_permission

    mini = FastAPI()

    async def override_db():
        factory = async_sessionmaker(
            bind=test_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
        async with factory() as session:
            yield session

    mini.dependency_overrides[get_db] = override_db

    @mini.get("/calificaciones/importar")
    async def importar(_: None = Depends(require_permission("calificaciones:importar"))):
        return {"ok": True}

    @mini.get("/equipos/asignar")
    async def asignar(_: None = Depends(require_permission("equipos:asignar"))):
        return {"ok": True}

    return mini


def _token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token

    return create_access_token(str(user_id), str(tenant_id), roles=[])


async def _make_user(db_session, tenant_id: uuid.UUID) -> object:
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant_id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


async def _make_permiso(db_session, nombre: str) -> object:
    from app.models.permiso import Permiso

    p = Permiso()
    p.nombre = nombre
    db_session.add(p)
    await db_session.flush()
    return p


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_alumno_no_puede_importar_calificaciones(db_session, test_engine, tenant):
    """ALUMNO sin permiso calificaciones:importar → 403."""
    alumno = await _make_user(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_profesor_puede_importar_calificaciones(db_session, test_engine, tenant):
    """PROFESOR con calificaciones:importar → 200."""
    from app.repositories.rol_repo import RolRepository

    permiso_cal = await _make_permiso(db_session, "calificaciones:importar")
    profesor = await _make_user(db_session, tenant.id)

    repo = RolRepository(db_session, tenant.id)
    rol_prof = await repo.create("PROFESOR_E2E")
    await db_session.flush()
    await repo.add_permiso(rol_prof.id, permiso_cal.id)
    await repo.asignar_rol(profesor.id, rol_prof.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(profesor.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_union_dos_roles_accede_a_ambos_permisos(db_session, test_engine, tenant):
    """Usuario con ROL_A (calificaciones) + ROL_B (equipos) accede a ambos endpoints."""
    from app.repositories.rol_repo import RolRepository

    permiso_cal = await _make_permiso(db_session, "calificaciones:importar")
    permiso_eq = await _make_permiso(db_session, "equipos:asignar")
    usuario = await _make_user(db_session, tenant.id)

    repo = RolRepository(db_session, tenant.id)
    rol_a = await repo.create("ROL_CAL")
    rol_b = await repo.create("ROL_EQ")
    await db_session.flush()

    await repo.add_permiso(rol_a.id, permiso_cal.id)
    await repo.add_permiso(rol_b.id, permiso_eq.id)
    await repo.asignar_rol(usuario.id, rol_a.id)
    await repo.asignar_rol(usuario.id, rol_b.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})
        r2 = await client.get("/equipos/asignar", headers={"Authorization": f"Bearer {token}"})

    assert r1.status_code == 200
    assert r2.status_code == 200


@pytest.mark.asyncio
async def test_admin_crea_rol_custom_y_usuario_ejerce_permiso(db_session, test_engine, tenant):
    """ADMIN crea rol custom, asigna permiso, usuario con ese rol puede ejercerlo."""
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    permiso_cal = await _make_permiso(db_session, "calificaciones:importar")
    usuario = await _make_user(db_session, tenant.id)
    await db_session.flush()

    service = RBACService(db_session)
    rol_custom = await service.create_rol(tenant.id, "ROL_CUSTOM")
    await db_session.flush()
    await service.add_permiso_a_rol(tenant.id, rol_custom.id, permiso_cal.id)
    await service.asignar_rol_a_usuario(tenant.id, usuario.id, rol_custom.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_desasignar_permiso_deja_sin_acceso(db_session, test_engine, tenant):
    """Desasignar permiso de rol → usuario pierde acceso en siguiente request."""
    from app.repositories.rol_repo import RolRepository
    from app.services.rbac_service import RBACService

    permiso_cal = await _make_permiso(db_session, "calificaciones:importar")
    usuario = await _make_user(db_session, tenant.id)

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create("ROL_UNASSIGN")
    await db_session.flush()
    await repo.add_permiso(rol.id, permiso_cal.id)
    await repo.asignar_rol(usuario.id, rol.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    # Antes — accede
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})
    assert r1.status_code == 200

    # Desasignar permiso
    service = RBACService(db_session)
    await service.remove_permiso_de_rol(tenant.id, rol.id, permiso_cal.id)
    await db_session.commit()

    # Después — 403
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r2 = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})
    assert r2.status_code == 403


@pytest.mark.asyncio
async def test_guard_pasa_permiso_base_para_propio(db_session, test_engine, tenant):
    """(propio): guard usa el permiso base; el Service es quien filtra por ownership.
    Aquí verificamos que el guard pasa — la restricción de ownership es del Service.
    """
    from app.repositories.rol_repo import RolRepository

    permiso_cal = await _make_permiso(db_session, "calificaciones:importar")
    profesor = await _make_user(db_session, tenant.id)

    repo = RolRepository(db_session, tenant.id)
    rol = await repo.create("PROFESOR_PROPIO")
    await db_session.flush()
    await repo.add_permiso(rol.id, permiso_cal.id)
    await repo.asignar_rol(profesor.id, rol.id)
    await db_session.commit()

    # El guard require_permission("calificaciones:importar") pasa aunque el rol
    # tenga semántica (propio) — el filtro de ownership es responsabilidad del Service.
    app = _make_app(test_engine)
    token = _token(profesor.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/calificaciones/importar", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200
