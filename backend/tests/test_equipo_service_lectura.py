"""
tests/test_equipo_service_lectura.py — TDD tests para operaciones de lectura de EquipoService (C-08, Task 9.4).

Valida:
  - mis_asignaciones filtra por usuario (retorna solo las de ese usuario)
  - listar filtra por cohorte
  - exportar_csv genera líneas correctas (header + 1 fila por asignación)
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.services.equipo_service import EquipoService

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
        slug=f"lectura-{uuid.uuid4().hex[:8]}",
        nombre="Lectura Test Tenant",
        estado=TenantEstado.activo,
    )
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def rol(db_session, tenant):
    from app.models.rol import Rol

    r = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(r)
    await db_session.flush()
    return r


async def _make_user(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"u-lect-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
        nombre="Test",
        apellidos="User",
        tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


async def _make_contexto(db_session, tenant):
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado

    mat = Materia(
        tenant_id=tenant.id,
        codigo=f"MAT{uuid.uuid4().hex[:4]}",
        nombre="Materia Test",
        estado=MateriaEstado.activa,
    )
    carr = Carrera(
        tenant_id=tenant.id,
        codigo=f"CAR{uuid.uuid4().hex[:4]}",
        nombre="Carrera Test",
        estado=CarreraEstado.activa,
    )
    db_session.add(mat)
    db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(
        tenant_id=tenant.id,
        carrera_id=carr.id,
        nombre=f"COH{uuid.uuid4().hex[:4]}",
        anio=2025,
        vig_desde=date.today(),
        estado=CohorteEstado.activa,
    )
    db_session.add(coh)
    await db_session.flush()
    return mat, carr, coh


# ---------------------------------------------------------------------------
# Tests: mis_asignaciones
# ---------------------------------------------------------------------------


class TestMisAsignaciones:
    @pytest.mark.asyncio
    async def test_mis_asignaciones_filtra_por_usuario(self, db_session, tenant, rol):
        """RED → GREEN: mis_asignaciones retorna solo las del usuario solicitado."""
        from app.models.asignacion import Asignacion

        u1 = await _make_user(db_session, tenant)
        u2 = await _make_user(db_session, tenant)
        mat, carr, coh = await _make_contexto(db_session, tenant)

        for u in [u1, u2]:
            db_session.add(Asignacion(
                tenant_id=tenant.id,
                usuario_id=u.id,
                rol_id=rol.id,
                materia_id=mat.id,
                carrera_id=carr.id,
                cohorte_id=coh.id,
                comisiones=[],
                desde=date.today(),
            ))
        await db_session.flush()

        service = EquipoService(db_session, tenant.id)

        result = await service.mis_asignaciones(usuario_id=u1.id)

        assert len(result) == 1
        assert result[0].usuario_id == u1.id

    @pytest.mark.asyncio
    async def test_mis_asignaciones_usuario_sin_asignaciones(self, db_session, tenant, rol):
        """TRIANGULATE: usuario sin asignaciones → lista vacía."""
        u = await _make_user(db_session, tenant)

        service = EquipoService(db_session, tenant.id)

        result = await service.mis_asignaciones(usuario_id=u.id)

        assert result == []


# ---------------------------------------------------------------------------
# Tests: listar
# ---------------------------------------------------------------------------


class TestListar:
    @pytest.mark.asyncio
    async def test_listar_filtra_por_cohorte(self, db_session, tenant, rol):
        """RED → GREEN: listar con cohorte_id retorna solo asignaciones de esa cohorte."""
        from app.models.asignacion import Asignacion

        u = await _make_user(db_session, tenant)
        mat1, carr1, coh1 = await _make_contexto(db_session, tenant)
        mat2, carr2, coh2 = await _make_contexto(db_session, tenant)

        db_session.add(Asignacion(
            tenant_id=tenant.id,
            usuario_id=u.id,
            rol_id=rol.id,
            materia_id=mat1.id,
            carrera_id=carr1.id,
            cohorte_id=coh1.id,
            comisiones=[],
            desde=date.today(),
        ))
        db_session.add(Asignacion(
            tenant_id=tenant.id,
            usuario_id=u.id,
            rol_id=rol.id,
            materia_id=mat2.id,
            carrera_id=carr2.id,
            cohorte_id=coh2.id,
            comisiones=[],
            desde=date.today(),
        ))
        await db_session.flush()

        service = EquipoService(db_session, tenant.id)

        result = await service.listar(cohorte_id=coh1.id)

        assert len(result) == 1
        assert result[0].cohorte_id == coh1.id


# ---------------------------------------------------------------------------
# Tests: exportar_csv
# ---------------------------------------------------------------------------


class TestExportarCSV:
    @pytest.mark.asyncio
    async def test_exportar_csv_genera_header_y_fila(self, db_session, tenant, rol):
        """RED → GREEN: exportar_csv retorna un generador con header + 1 fila por asignación."""
        from app.models.asignacion import Asignacion

        u = await _make_user(db_session, tenant)
        mat, carr, coh = await _make_contexto(db_session, tenant)

        db_session.add(Asignacion(
            tenant_id=tenant.id,
            usuario_id=u.id,
            rol_id=rol.id,
            materia_id=mat.id,
            carrera_id=carr.id,
            cohorte_id=coh.id,
            comisiones=[],
            desde=date.today(),
        ))
        await db_session.flush()

        service = EquipoService(db_session, tenant.id)

        generator = await service.exportar_csv()
        lines = list(generator)

        assert len(lines) == 2
        assert "asignacion_id" in lines[0]
        assert "estado_vigencia" in lines[0]

    @pytest.mark.asyncio
    async def test_exportar_csv_sin_asignaciones_solo_header(self, db_session, tenant, rol):
        """TRIANGULATE: sin asignaciones → solo header."""
        service = EquipoService(db_session, tenant.id)

        generator = await service.exportar_csv()
        lines = list(generator)

        assert len(lines) == 1
        assert "asignacion_id" in lines[0]
