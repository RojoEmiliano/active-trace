"""
tests/test_equipo_service_clonar.py — TDD tests para EquipoService.clonar (C-08, Task 9.2).

Strict TDD:
  RED:  clonar copia asignaciones vigentes con nuevas fechas (distintas FK destino)
  GREEN: implementar
  TRIANGULATE:
    - origen sin vigentes → devuelve lista vacía
    - asignaciones vencidas en origen NO se clonan
"""
import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.schemas.equipo import EquipoClonarInput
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
        slug=f"clonar-{uuid.uuid4().hex[:8]}",
        nombre="Clonar Test Tenant",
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

    email = f"u-clonar-{uuid.uuid4().hex[:8]}@example.com"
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
    """Crea Materia, Carrera, Cohorte para el tenant."""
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
# Tests: clonar
# ---------------------------------------------------------------------------


class TestClonar:
    """Strict TDD cycle para EquipoService.clonar."""

    @pytest.mark.asyncio
    async def test_clonar_copia_vigentes_con_nuevas_fechas(self, db_session, tenant, rol):
        """RED → GREEN: clonar duplica asignaciones vigentes al destino con nuevas fechas."""
        from app.models.asignacion import Asignacion

        u1 = await _make_user(db_session, tenant)
        u2 = await _make_user(db_session, tenant)
        mat_o, carr_o, coh_o = await _make_contexto(db_session, tenant)
        mat_d, carr_d, coh_d = await _make_contexto(db_session, tenant)

        # Crear 2 asignaciones vigentes en el origen
        for u in [u1, u2]:
            a = Asignacion(
                tenant_id=tenant.id,
                usuario_id=u.id,
                rol_id=rol.id,
                materia_id=mat_o.id,
                carrera_id=carr_o.id,
                cohorte_id=coh_o.id,
                comisiones=[],
                desde=date.today(),
            )
            db_session.add(a)
        await db_session.flush()

        service = EquipoService(db_session, tenant.id)
        nuevas_fechas = date.today() + timedelta(days=180)
        body = EquipoClonarInput(
            materia_id_origen=mat_o.id,
            carrera_id_origen=carr_o.id,
            cohorte_id_origen=coh_o.id,
            materia_id_destino=mat_d.id,
            carrera_id_destino=carr_d.id,
            cohorte_id_destino=coh_d.id,
            desde_nuevo=nuevas_fechas,
        )

        clonadas = await service.clonar(body, actor_id=u1.id)

        assert len(clonadas) == 2
        for c in clonadas:
            assert c.materia_id == mat_d.id
            assert c.carrera_id == carr_d.id
            assert c.cohorte_id == coh_d.id
            assert c.desde == nuevas_fechas

    @pytest.mark.asyncio
    async def test_clonar_origen_vacio_retorna_lista_vacia(self, db_session, tenant, rol):
        """TRIANGULATE: origen sin asignaciones vigentes → lista vacía."""
        mat_o, carr_o, coh_o = await _make_contexto(db_session, tenant)
        mat_d, carr_d, coh_d = await _make_contexto(db_session, tenant)

        service = EquipoService(db_session, tenant.id)
        body = EquipoClonarInput(
            materia_id_origen=mat_o.id,
            carrera_id_origen=carr_o.id,
            cohorte_id_origen=coh_o.id,
            materia_id_destino=mat_d.id,
            carrera_id_destino=carr_d.id,
            cohorte_id_destino=coh_d.id,
            desde_nuevo=date.today(),
        )

        clonadas = await service.clonar(body, actor_id=uuid.uuid4())

        assert clonadas == []

    @pytest.mark.asyncio
    async def test_clonar_no_copia_vencidas(self, db_session, tenant, rol):
        """TRIANGULATE: asignaciones con hasta < hoy no se clonan (solo vigentes)."""
        from app.models.asignacion import Asignacion

        u1 = await _make_user(db_session, tenant)
        mat_o, carr_o, coh_o = await _make_contexto(db_session, tenant)
        mat_d, carr_d, coh_d = await _make_contexto(db_session, tenant)

        ayer = date.today() - timedelta(days=1)
        vencida = Asignacion(
            tenant_id=tenant.id,
            usuario_id=u1.id,
            rol_id=rol.id,
            materia_id=mat_o.id,
            carrera_id=carr_o.id,
            cohorte_id=coh_o.id,
            comisiones=[],
            desde=date.today() - timedelta(days=30),
            hasta=ayer,
        )
        db_session.add(vencida)
        await db_session.flush()

        service = EquipoService(db_session, tenant.id)
        body = EquipoClonarInput(
            materia_id_origen=mat_o.id,
            carrera_id_origen=carr_o.id,
            cohorte_id_origen=coh_o.id,
            materia_id_destino=mat_d.id,
            carrera_id_destino=carr_d.id,
            cohorte_id_destino=coh_d.id,
            desde_nuevo=date.today(),
        )

        clonadas = await service.clonar(body, actor_id=u1.id)

        assert clonadas == []
