"""
tests/test_usuario_repo.py — TDD tests para UsuarioRepository C-07 (Task 9.3).

Valida los métodos nuevos:
  - get_by_email_hash: lookup tenant-scoped por hash
  - list_by_estado: filtra por UsuarioEstado con scope de tenant
  - update: actualización parcial de campos

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.usuario import Usuario, UsuarioEstado
from app.repositories.usuario_repo import UsuarioRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


@pytest_asyncio.fixture
async def db_session(test_engine, all_tables) -> AsyncSession:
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
        slug=f"usr-repo-{uuid.uuid4().hex[:8]}",
        nombre="Usuario Repo Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def tenant_b(db_session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"usr-repo-b-{uuid.uuid4().hex[:8]}",
        nombre="Usuario Repo Test B",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


async def _make_usuario(db_session, tenant, *, email=None, estado=UsuarioEstado.activo):
    from app.core.security import compute_email_lookup_hash, hash_password

    email = email or f"usr-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
        estado=estado,
    )
    db_session.add(u)
    await db_session.flush()
    return u


# ---------------------------------------------------------------------------
# Tests: get_by_email_hash
# ---------------------------------------------------------------------------


class TestGetByEmailHash:
    """Validar get_by_email_hash: lookup tenant-scoped por HMAC hash."""

    @pytest.mark.asyncio
    async def test_encuentra_usuario_en_mismo_tenant(self, db_session, tenant):
        from app.core.security import compute_email_lookup_hash

        email = f"encontrar-{uuid.uuid4().hex[:8]}@example.com"
        u = await _make_usuario(db_session, tenant, email=email)
        repo = UsuarioRepository(db_session, tenant.id)

        found = await repo.get_by_email_hash(compute_email_lookup_hash(email))

        assert found is not None
        assert found.id == u.id

    @pytest.mark.asyncio
    async def test_no_encuentra_usuario_de_otro_tenant(self, db_session, tenant, tenant_b):
        from app.core.security import compute_email_lookup_hash

        email = f"otro-tenant-{uuid.uuid4().hex[:8]}@example.com"
        await _make_usuario(db_session, tenant, email=email)
        repo_b = UsuarioRepository(db_session, tenant_b.id)

        found = await repo_b.get_by_email_hash(compute_email_lookup_hash(email))

        assert found is None

    @pytest.mark.asyncio
    async def test_hash_inexistente_retorna_none(self, db_session, tenant):
        repo = UsuarioRepository(db_session, tenant.id)

        found = await repo.get_by_email_hash("hash_inexistente_aabbcc")

        assert found is None


# ---------------------------------------------------------------------------
# Tests: list_by_estado
# ---------------------------------------------------------------------------


class TestListByEstado:
    """Validar list_by_estado: filtrado y aislamiento de tenant."""

    @pytest.mark.asyncio
    async def test_lista_todos_cuando_estado_es_none(self, db_session, tenant):
        await _make_usuario(db_session, tenant, estado=UsuarioEstado.activo)
        await _make_usuario(db_session, tenant, estado=UsuarioEstado.inactivo)
        repo = UsuarioRepository(db_session, tenant.id)

        todos = await repo.list_by_estado(None)

        assert len(todos) == 2

    @pytest.mark.asyncio
    async def test_filtra_por_estado_activo(self, db_session, tenant):
        await _make_usuario(db_session, tenant, estado=UsuarioEstado.activo)
        await _make_usuario(db_session, tenant, estado=UsuarioEstado.activo)
        await _make_usuario(db_session, tenant, estado=UsuarioEstado.inactivo)
        repo = UsuarioRepository(db_session, tenant.id)

        activos = await repo.list_by_estado(UsuarioEstado.activo)

        assert len(activos) == 2
        assert all(u.estado == UsuarioEstado.activo for u in activos)

    @pytest.mark.asyncio
    async def test_no_lista_usuarios_de_otro_tenant(self, db_session, tenant, tenant_b):
        await _make_usuario(db_session, tenant)
        await _make_usuario(db_session, tenant_b)
        repo_a = UsuarioRepository(db_session, tenant.id)

        resultado = await repo_a.list_by_estado(None)

        assert len(resultado) == 1
        assert resultado[0].tenant_id == tenant.id


# ---------------------------------------------------------------------------
# Tests: update
# ---------------------------------------------------------------------------


class TestUpdate:
    """Validar update: actualización parcial de campos."""

    @pytest.mark.asyncio
    async def test_actualiza_campo_nombre(self, db_session, tenant):
        u = await _make_usuario(db_session, tenant)
        repo = UsuarioRepository(db_session, tenant.id)

        await repo.update(u, {"nombre": "Juan"})
        await db_session.flush()

        loaded = await repo.get_by_id(u.id)
        assert loaded.nombre == "Juan"

    @pytest.mark.asyncio
    async def test_actualiza_estado_a_inactivo(self, db_session, tenant):
        u = await _make_usuario(db_session, tenant, estado=UsuarioEstado.activo)
        repo = UsuarioRepository(db_session, tenant.id)

        await repo.update(u, {"estado": UsuarioEstado.inactivo})
        await db_session.flush()

        loaded = await repo.get_by_id(u.id)
        assert loaded.estado == UsuarioEstado.inactivo

    @pytest.mark.asyncio
    async def test_actualiza_multiples_campos(self, db_session, tenant):
        u = await _make_usuario(db_session, tenant)
        repo = UsuarioRepository(db_session, tenant.id)

        await repo.update(u, {"nombre": "Ana", "apellidos": "García", "legajo": "L001"})
        await db_session.flush()

        loaded = await repo.get_by_id(u.id)
        assert loaded.nombre == "Ana"
        assert loaded.apellidos == "García"
        assert loaded.legajo == "L001"
