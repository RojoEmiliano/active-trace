"""
tests/test_equipo_service_vigencia.py — TDD tests para EquipoService.modificar_vigencia (C-08, Task 9.3).

Strict TDD:
  RED:  vigencia actualiza N filas de la tripleta
  GREEN: implementar
  TRIANGULATE: tripleta sin asignaciones → 0 actualizadas
"""
import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.schemas.equipo import EquipoVigenciaInput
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
        slug=f"vig-{uuid.uuid4().hex[:8]}",
        nombre="Vigencia Test Tenant",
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

    email = f"u-vig-{uuid.uuid4().hex[:8]}@example.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("Pass!"),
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
# Tests: modificar_vigencia
# ---------------------------------------------------------------------------


class TestModificarVigencia:
    """Strict TDD cycle para EquipoService.modificar_vigencia."""

    @pytest.mark.asyncio
    async def test_vigencia_actualiza_n_filas(self, db_session, tenant, rol):
        """RED → GREEN: modifica hasta de las N asignaciones de la tripleta."""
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
        nueva_hasta = date.today() + timedelta(days=60)
        body = EquipoVigenciaInput(
            materia_id=mat.id,
            carrera_id=carr.id,
            cohorte_id=coh.id,
            hasta=nueva_hasta,
        )

        resultado = await service.modificar_vigencia(body, actor_id=u1.id)

        assert resultado["actualizadas"] == 2

    @pytest.mark.asyncio
    async def test_vigencia_tripleta_sin_asignaciones_retorna_cero(self, db_session, tenant, rol):
        """TRIANGULATE: tripleta sin asignaciones → 0 actualizadas."""
        mat, carr, coh = await _make_contexto(db_session, tenant)
        actor = await _make_user(db_session, tenant)

        service = EquipoService(db_session, tenant.id)
        body = EquipoVigenciaInput(
            materia_id=mat.id,
            carrera_id=carr.id,
            cohorte_id=coh.id,
            hasta=date.today() + timedelta(days=30),
        )

        resultado = await service.modificar_vigencia(body, actor_id=actor.id)

        assert resultado["actualizadas"] == 0

    @pytest.mark.asyncio
    async def test_vigencia_body_sin_campos_retorna_cero(self, db_session, tenant, rol):
        """TRIANGULATE: body sin desde ni hasta → no lanza excepción, retorna 0."""
        mat, carr, coh = await _make_contexto(db_session, tenant)
        actor = await _make_user(db_session, tenant)

        service = EquipoService(db_session, tenant.id)
        body = EquipoVigenciaInput(
            materia_id=mat.id,
            carrera_id=carr.id,
            cohorte_id=coh.id,
        )

        resultado = await service.modificar_vigencia(body, actor_id=actor.id)

        assert resultado["actualizadas"] == 0
