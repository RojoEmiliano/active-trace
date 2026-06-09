"""
tests/test_padron_service.py — TDD tests para PadronService (C-09, Task 10.3).

Strict TDD:
  RED:  cargar crea VersionPadron + N EntradaPadron
  GREEN: implementar
  TRIANGULATE:
    - segunda carga desactiva la primera versión
    - vaciar soft-delete las entradas y desactiva la versión
    - cargar linkea usuario si email coincide
"""
import csv
import io
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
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
async def db_session(test_engine) -> AsyncSession:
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
    t = Tenant(slug=f"svc-{uuid.uuid4().hex[:8]}", nombre="SVC Test", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def ctx(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado
    from app.models.usuario import Usuario

    mat = Materia(tenant_id=tenant.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Mat", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=tenant.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Car", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(
        tenant_id=tenant.id, carrera_id=carr.id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    db_session.add(coh)
    await db_session.flush()

    email = f"actor-{uuid.uuid4().hex[:8]}@t.com"
    actor = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant.id,
    )
    db_session.add(actor)
    await db_session.commit()
    return {"mat": mat, "coh": coh, "actor": actor}


def _csv_bytes(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return buf.getvalue().encode("utf-8")


SAMPLE_ROWS = [
    {"nombre": "Ana", "apellidos": "García", "email": "ana@example.com"},
    {"nombre": "Luis", "apellidos": "Pérez", "email": "luis@example.com"},
]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestPadronService:

    @pytest.mark.asyncio
    async def test_cargar_crea_version_y_entradas(self, db_session, tenant, ctx):
        """RED → GREEN: cargar devuelve VersionPadron con N EntradaPadron."""
        from app.services.padron_service import PadronService
        from app.repositories.entrada_padron_repo import EntradaPadronRepository

        service = PadronService(db_session, tenant.id)
        data = _csv_bytes(SAMPLE_ROWS)

        version = await service.cargar(
            materia_id=ctx["mat"].id,
            cohorte_id=ctx["coh"].id,
            file_bytes=data,
            filename="padron.csv",
            actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        assert version.id is not None
        assert version.activa is True

        ep_repo = EntradaPadronRepository(db_session, tenant.id)
        entradas = await ep_repo.list_by_version(version.id)
        assert len(entradas) == 2

    @pytest.mark.asyncio
    async def test_segunda_carga_desactiva_primera(self, db_session, tenant, ctx):
        """TRIANGULATE: segunda carga deja la primera versión inactiva."""
        from app.services.padron_service import PadronService
        from app.repositories.version_padron_repo import VersionPadronRepository

        service = PadronService(db_session, tenant.id)
        data = _csv_bytes(SAMPLE_ROWS)

        v1 = await service.cargar(
            materia_id=ctx["mat"].id, cohorte_id=ctx["coh"].id,
            file_bytes=data, filename="padron.csv", actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        v2 = await service.cargar(
            materia_id=ctx["mat"].id, cohorte_id=ctx["coh"].id,
            file_bytes=data, filename="padron.csv", actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        await db_session.refresh(v1)
        assert v1.activa is False
        assert v2.activa is True

        vp_repo = VersionPadronRepository(db_session, tenant.id)
        activa = await vp_repo.get_activa(ctx["mat"].id, ctx["coh"].id)
        assert activa.id == v2.id

    @pytest.mark.asyncio
    async def test_vaciar_soft_delete_entradas(self, db_session, tenant, ctx):
        """TRIANGULATE: vaciar retorna N filas vaciadas y desactiva la versión."""
        from app.services.padron_service import PadronService
        from app.repositories.version_padron_repo import VersionPadronRepository

        service = PadronService(db_session, tenant.id)
        data = _csv_bytes(SAMPLE_ROWS)

        await service.cargar(
            materia_id=ctx["mat"].id, cohorte_id=ctx["coh"].id,
            file_bytes=data, filename="padron.csv", actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        vaciadas = await service.vaciar(
            materia_id=ctx["mat"].id, cohorte_id=ctx["coh"].id,
            actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        assert vaciadas == 2

        vp_repo = VersionPadronRepository(db_session, tenant.id)
        activa = await vp_repo.get_activa(ctx["mat"].id, ctx["coh"].id)
        assert activa is None

    @pytest.mark.asyncio
    async def test_cargar_linkea_usuario_existente(self, db_session, tenant, ctx):
        """TRIANGULATE: si el email de la fila coincide con un usuario, se linkea."""
        from app.core.security import compute_email_lookup_hash, hash_password
        from app.models.usuario import Usuario
        from app.repositories.entrada_padron_repo import EntradaPadronRepository
        from app.services.padron_service import PadronService

        # Crear usuario con email que coincide con fila del padrón
        linked_email = "linked@example.com"
        u = Usuario(
            email=linked_email,
            email_lookup_hash=compute_email_lookup_hash(linked_email),
            password_hash=hash_password("P!"),
            tenant_id=tenant.id,
        )
        db_session.add(u)
        await db_session.commit()

        rows = [{"nombre": "Linked", "apellidos": "User", "email": linked_email}]
        service = PadronService(db_session, tenant.id)
        version = await service.cargar(
            materia_id=ctx["mat"].id, cohorte_id=ctx["coh"].id,
            file_bytes=_csv_bytes(rows), filename="padron.csv",
            actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        ep_repo = EntradaPadronRepository(db_session, tenant.id)
        entradas = await ep_repo.list_by_version(version.id)
        assert len(entradas) == 1
        assert entradas[0].usuario_id == u.id
