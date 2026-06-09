"""
tests/test_version_padron_repo.py — TDD tests para VersionPadronRepository (C-09, Task 10.1).

Strict TDD:
  RED:  get_activa retorna la versión activa
  GREEN: implementar
  TRIANGULATE:
    - desactivar_activa pone activa=False
    - segunda carga desactiva la primera
    - list_by_tripleta devuelve historial completo
"""
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.version_padron import VersionPadron
from app.repositories.version_padron_repo import VersionPadronRepository

pytestmark = pytest.mark.integration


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
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"vp-{uuid.uuid4().hex[:8]}", nombre="VP Test", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def ctx(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado
    from app.models.usuario import Usuario
    from datetime import date

    mat = Materia(tenant_id=tenant.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Mat", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=tenant.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Car", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(tenant_id=tenant.id, carrera_id=carr.id, nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025, vig_desde=date.today(), estado=CohorteEstado.activa)
    db_session.add(coh)
    await db_session.flush()

    email = f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(email=email, email_lookup_hash=compute_email_lookup_hash(email), password_hash=hash_password("P!"), tenant_id=tenant.id)
    db_session.add(u)
    await db_session.flush()

    return {"mat": mat, "coh": coh, "user": u}


def _make_version(tenant_id, materia_id, cohorte_id, user_id, activa=False):
    return VersionPadron(
        tenant_id=tenant_id,
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        cargado_por=user_id,
        cargado_at=datetime.now(timezone.utc),
        activa=activa,
    )


class TestVersionPadronRepo:

    @pytest.mark.asyncio
    async def test_get_activa_retorna_version_activa(self, db_session, tenant, ctx):
        """RED → GREEN: get_activa retorna la versión con activa=True."""
        repo = VersionPadronRepository(db_session, tenant.id)
        v = _make_version(tenant.id, ctx["mat"].id, ctx["coh"].id, ctx["user"].id, activa=True)
        db_session.add(v)
        await db_session.flush()

        result = await repo.get_activa(ctx["mat"].id, ctx["coh"].id)

        assert result is not None
        assert result.id == v.id
        assert result.activa is True

    @pytest.mark.asyncio
    async def test_get_activa_sin_version_retorna_none(self, db_session, tenant, ctx):
        """TRIANGULATE: sin versiones → None."""
        repo = VersionPadronRepository(db_session, tenant.id)

        result = await repo.get_activa(ctx["mat"].id, ctx["coh"].id)

        assert result is None

    @pytest.mark.asyncio
    async def test_desactivar_activa_pone_false(self, db_session, tenant, ctx):
        """TRIANGULATE: desactivar_activa pone activa=False en la versión activa."""
        repo = VersionPadronRepository(db_session, tenant.id)
        v = _make_version(tenant.id, ctx["mat"].id, ctx["coh"].id, ctx["user"].id, activa=True)
        db_session.add(v)
        await db_session.flush()

        await repo.desactivar_activa(ctx["mat"].id, ctx["coh"].id)
        await db_session.refresh(v)

        assert v.activa is False

    @pytest.mark.asyncio
    async def test_segunda_carga_desactiva_primera(self, db_session, tenant, ctx):
        """TRIANGULATE: activar segunda versión deja la primera inactiva."""
        repo = VersionPadronRepository(db_session, tenant.id)
        v1 = _make_version(tenant.id, ctx["mat"].id, ctx["coh"].id, ctx["user"].id, activa=True)
        db_session.add(v1)
        await db_session.flush()

        await repo.desactivar_activa(ctx["mat"].id, ctx["coh"].id)
        v2 = _make_version(tenant.id, ctx["mat"].id, ctx["coh"].id, ctx["user"].id, activa=True)
        await repo.save(v2)

        await db_session.refresh(v1)
        assert v1.activa is False
        assert v2.activa is True

    @pytest.mark.asyncio
    async def test_list_by_tripleta_retorna_historial(self, db_session, tenant, ctx):
        """TRIANGULATE: list_by_tripleta retorna todas las versiones."""
        repo = VersionPadronRepository(db_session, tenant.id)
        for _ in range(3):
            v = _make_version(tenant.id, ctx["mat"].id, ctx["coh"].id, ctx["user"].id, activa=False)
            db_session.add(v)
        await db_session.flush()

        versiones = await repo.list_by_tripleta(ctx["mat"].id, ctx["coh"].id)

        assert len(versiones) == 3
