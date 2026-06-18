"""
tests/test_asignacion_repo.py — TDD tests para AsignacionRepository (C-07, Task 9.4).

Valida:
  - list_vigentes: filtra desde/hasta correctamente
  - list_by_usuario: todas las asignaciones de un usuario
  - list_by_filtro: rol_id, materia_id, vigentes_only
  - list_con_nombres: carrera_id filter
  - update: actualización parcial

Strict TDD: RED → GREEN → TRIANGULATE.
"""
import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.asignacion import Asignacion
from app.repositories.asignacion_repo import AsignacionRepository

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
        slug=f"asig-repo-{uuid.uuid4().hex[:8]}",
        nombre="AsignacionRepo Test",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def usuario(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"asig-u-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def rol(db_session, tenant):
    from app.models.rol import Rol

    r = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(r)
    await db_session.flush()
    return r


async def _make_asignacion(db_session, tenant, usuario, rol, *, desde=None, hasta=None):
    hoy = date.today()
    a = Asignacion(
        tenant_id=tenant.id,
        usuario_id=usuario.id,
        rol_id=rol.id,
        desde=desde or hoy,
        hasta=hasta,
        comisiones=[],
    )
    db_session.add(a)
    await db_session.flush()
    return a


# ---------------------------------------------------------------------------
# Tests: list_vigentes
# ---------------------------------------------------------------------------


class TestListVigentes:
    """Validar que list_vigentes filtra correctamente por fechas."""

    @pytest.mark.asyncio
    async def test_devuelve_asignacion_sin_hasta(self, db_session, tenant, usuario, rol):
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=None)
        repo = AsignacionRepository(db_session, tenant.id)

        vigentes = await repo.list_vigentes()

        assert len(vigentes) == 1

    @pytest.mark.asyncio
    async def test_devuelve_asignacion_hasta_futuro(self, db_session, tenant, usuario, rol):
        futuro = date.today() + timedelta(days=30)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=futuro)
        repo = AsignacionRepository(db_session, tenant.id)

        vigentes = await repo.list_vigentes()

        assert len(vigentes) == 1

    @pytest.mark.asyncio
    async def test_excluye_asignacion_hasta_pasado(self, db_session, tenant, usuario, rol):
        pasado = date.today() - timedelta(days=1)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=pasado)
        repo = AsignacionRepository(db_session, tenant.id)

        vigentes = await repo.list_vigentes()

        assert len(vigentes) == 0

    @pytest.mark.asyncio
    async def test_filtra_por_usuario_id(self, db_session, tenant, usuario, rol):
        from app.core.security import compute_email_lookup_hash, hash_password
        from app.models.usuario import Usuario

        email2 = f"asig-u2-{uuid.uuid4().hex[:8]}@example.com"
        u2 = Usuario(
            email=email2,
            email_lookup_hash=compute_email_lookup_hash(email2),
            password_hash=hash_password("Pass!"),
            tenant_id=tenant.id,
        )
        db_session.add(u2)
        await db_session.flush()

        await _make_asignacion(db_session, tenant, usuario, rol)
        await _make_asignacion(db_session, tenant, u2, rol)
        repo = AsignacionRepository(db_session, tenant.id)

        vigentes_u1 = await repo.list_vigentes(usuario_id=usuario.id)

        assert len(vigentes_u1) == 1
        assert vigentes_u1[0].usuario_id == usuario.id


# ---------------------------------------------------------------------------
# Tests: list_by_usuario
# ---------------------------------------------------------------------------


class TestListByUsuario:
    """Validar que list_by_usuario retorna todas (vigentes y vencidas)."""

    @pytest.mark.asyncio
    async def test_retorna_vigente_y_vencida(self, db_session, tenant, usuario, rol):
        pasado = date.today() - timedelta(days=5)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=None)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=pasado)
        repo = AsignacionRepository(db_session, tenant.id)

        todas = await repo.list_by_usuario(usuario.id)

        assert len(todas) == 2

    @pytest.mark.asyncio
    async def test_retorna_vacio_si_no_tiene_asignaciones(self, db_session, tenant, usuario):
        repo = AsignacionRepository(db_session, tenant.id)

        todas = await repo.list_by_usuario(usuario.id)

        assert todas == []


# ---------------------------------------------------------------------------
# Tests: list_by_filtro
# ---------------------------------------------------------------------------


class TestListByFiltro:
    """Validar filtros de list_by_filtro."""

    @pytest.mark.asyncio
    async def test_filtra_por_rol_id(self, db_session, tenant, usuario, rol):
        from app.models.rol import Rol

        rol2 = Rol(tenant_id=tenant.id, nombre=f"ROL2_{uuid.uuid4().hex[:6]}")
        db_session.add(rol2)
        await db_session.flush()

        await _make_asignacion(db_session, tenant, usuario, rol)
        await _make_asignacion(db_session, tenant, usuario, rol2)
        repo = AsignacionRepository(db_session, tenant.id)

        resultado = await repo.list_by_filtro(rol_id=rol.id)

        assert len(resultado) == 1
        assert resultado[0].rol_id == rol.id

    @pytest.mark.asyncio
    async def test_vigentes_only_excluye_vencidas(self, db_session, tenant, usuario, rol):
        pasado = date.today() - timedelta(days=2)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=None)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=pasado)
        repo = AsignacionRepository(db_session, tenant.id)

        vigentes = await repo.list_by_filtro(vigentes_only=True)

        assert len(vigentes) == 1

    @pytest.mark.asyncio
    async def test_sin_filtros_retorna_todas(self, db_session, tenant, usuario, rol):
        pasado = date.today() - timedelta(days=2)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=None)
        await _make_asignacion(db_session, tenant, usuario, rol, hasta=pasado)
        repo = AsignacionRepository(db_session, tenant.id)

        todas = await repo.list_by_filtro()

        assert len(todas) == 2


# ---------------------------------------------------------------------------
# Tests: update
# ---------------------------------------------------------------------------


class TestUpdate:
    """Validar update: actualización parcial de asignacion."""

    @pytest.mark.asyncio
    async def test_actualiza_hasta(self, db_session, tenant, usuario, rol):
        a = await _make_asignacion(db_session, tenant, usuario, rol, hasta=None)
        nueva_hasta = date.today() + timedelta(days=10)
        repo = AsignacionRepository(db_session, tenant.id)

        await repo.update(a, {"hasta": nueva_hasta})
        await db_session.flush()

        loaded = await repo.get_by_id(a.id)
        assert loaded.hasta == nueva_hasta

    @pytest.mark.asyncio
    async def test_actualiza_comisiones(self, db_session, tenant, usuario, rol):
        a = await _make_asignacion(db_session, tenant, usuario, rol)
        repo = AsignacionRepository(db_session, tenant.id)

        await repo.update(a, {"comisiones": ["COM-1", "COM-2"]})
        await db_session.flush()

        loaded = await repo.get_by_id(a.id)
        assert loaded.comisiones == ["COM-1", "COM-2"]


# ---------------------------------------------------------------------------
# Tests: list_con_nombres — filtro por carrera_id
# ---------------------------------------------------------------------------


async def _make_carrera(db_session, tenant):
    from app.models.carrera import Carrera, CarreraEstado

    c = Carrera(
        tenant_id=tenant.id,
        codigo=f"CAR-{uuid.uuid4().hex[:4]}",
        nombre=f"Carrera {uuid.uuid4().hex[:4]}",
        estado=CarreraEstado.activa,
    )
    db_session.add(c)
    await db_session.flush()
    return c


async def _make_materia(db_session, tenant):
    from app.models.materia import Materia, MateriaEstado

    m = Materia(
        tenant_id=tenant.id,
        codigo=f"MAT-{uuid.uuid4().hex[:4]}",
        nombre=f"Materia {uuid.uuid4().hex[:4]}",
        estado=MateriaEstado.activa,
    )
    db_session.add(m)
    await db_session.flush()
    return m


class TestListConNombresCarreraId:
    """Validar que list_con_nombres acepta y aplica el filtro carrera_id."""

    @pytest.mark.asyncio
    async def test_filtra_asignaciones_por_carrera(self, db_session, tenant, usuario, rol):
        carrera = await _make_carrera(db_session, tenant)
        materia = await _make_materia(db_session, tenant)

        con_carrera = Asignacion(
            tenant_id=tenant.id,
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
            hasta=None,
            carrera_id=carrera.id,
            materia_id=materia.id,
            comisiones=[],
        )
        sin_carrera = Asignacion(
            tenant_id=tenant.id,
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
            hasta=None,
            carrera_id=None,
            comisiones=[],
        )
        db_session.add(con_carrera)
        db_session.add(sin_carrera)
        await db_session.flush()

        repo = AsignacionRepository(db_session, tenant.id)
        resultado = await repo.list_con_nombres(carrera_id=carrera.id)

        assert len(resultado) == 1
        assert resultado[0].asignacion.carrera_id == carrera.id

    @pytest.mark.asyncio
    async def test_sin_filtro_retorna_ambas(self, db_session, tenant, usuario, rol):
        carrera = await _make_carrera(db_session, tenant)

        con_carrera = Asignacion(
            tenant_id=tenant.id,
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
            hasta=None,
            carrera_id=carrera.id,
            comisiones=[],
        )
        sin_carrera = Asignacion(
            tenant_id=tenant.id,
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
            hasta=None,
            carrera_id=None,
            comisiones=[],
        )
        db_session.add(con_carrera)
        db_session.add(sin_carrera)
        await db_session.flush()

        repo = AsignacionRepository(db_session, tenant.id)
        resultado = await repo.list_con_nombres()

        assert len(resultado) == 2

    @pytest.mark.asyncio
    async def test_materia_nombre_resuelto_en_join(self, db_session, tenant, usuario, rol):
        carrera = await _make_carrera(db_session, tenant)
        materia = await _make_materia(db_session, tenant)

        a = Asignacion(
            tenant_id=tenant.id,
            usuario_id=usuario.id,
            rol_id=rol.id,
            desde=date.today(),
            hasta=None,
            carrera_id=carrera.id,
            materia_id=materia.id,
            comisiones=[],
        )
        db_session.add(a)
        await db_session.flush()

        repo = AsignacionRepository(db_session, tenant.id)
        resultado = await repo.list_con_nombres(carrera_id=carrera.id)

        assert len(resultado) == 1
        assert resultado[0].materia_nombre == materia.nombre
