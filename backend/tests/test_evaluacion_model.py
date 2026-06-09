"""
tests/test_evaluacion_model.py — TDD tests para modelos de evaluacion/coloquio (C-14).

Strict TDD:
  Task 7.1 — construcción y validación de Evaluacion, ReservaEvaluacion, ResultadoEvaluacion
           → tenant_id obligatorio, deleted_at default None, enums válidos
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixture de tablas (mismo patrón que test_comunicacion_service.py)
# ---------------------------------------------------------------------------

async def _drop_all_clean(conn) -> None:
    from app.core.database import Base
    import app.models  # noqa: F401
    from sqlalchemy import text

    await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
    result = await conn.execute(
        text(
            "SELECT typname FROM pg_type "
            "WHERE typcategory = 'E' "
            "AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')"
        )
    )
    for (typname,) in result.fetchall():
        await conn.execute(text(f'DROP TYPE IF EXISTS "{typname}" CASCADE'))


@pytest_asyncio.fixture(autouse=True)
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await _drop_all_clean(conn)


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
    factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"em-{uuid.uuid4().hex[:8]}", nombre="Test EM", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre="Materia Test",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id,
        codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera Test",
        estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    from datetime import date
    c = Cohorte(
        tenant_id=tenant_id,
        carrera_id=carrera_id,
        nombre=f"K{uuid.uuid4().hex[:4]}",
        anio=2026,
        vig_desde=date.today(),
        estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_usuario(session, tenant_id):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"user-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


# ---------------------------------------------------------------------------
# Task 7.1 — RED → GREEN: construcción de modelos
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_evaluacion_construccion_valida(db_session):
    """Evaluacion se construye con todos los campos requeridos y defaults correctos."""
    from app.models.evaluacion import Evaluacion, EvaluacionTipo

    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)

    ev = Evaluacion(
        tenant_id=tenant.id,
        materia_id=materia.id,
        cohorte_id=cohorte.id,
        tipo=EvaluacionTipo.coloquio,
        instancia="Primer Coloquio",
        dias_disponibles=5,
        fecha_inicio=datetime.now(timezone.utc),
        cupos_por_dia=3,
    )
    db_session.add(ev)
    await db_session.flush()

    assert ev.id is not None
    assert ev.tenant_id == tenant.id
    assert ev.tipo == EvaluacionTipo.coloquio
    assert ev.deleted_at is None  # soft delete default


@pytest.mark.asyncio
async def test_evaluacion_tenant_id_obligatorio(db_session):
    """Evaluacion requiere tenant_id — no puede persistir sin él."""
    from app.models.evaluacion import Evaluacion, EvaluacionTipo
    from sqlalchemy.exc import IntegrityError

    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)

    ev = Evaluacion(
        materia_id=materia.id,
        cohorte_id=cohorte.id,
        tipo=EvaluacionTipo.coloquio,
        instancia="Sin Tenant",
        dias_disponibles=5,
        fecha_inicio=datetime.now(timezone.utc),
        cupos_por_dia=3,
    )
    # Sin tenant_id — debe fallar al flush por NOT NULL constraint
    db_session.add(ev)
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_reserva_evaluacion_construccion(db_session):
    """ReservaEvaluacion se construye con estado Activa por defecto."""
    from app.models.evaluacion import (
        Evaluacion, EvaluacionTipo, ReservaEvaluacion, ReservaEstado,
    )

    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    usuario = await _make_usuario(db_session, tenant.id)

    ev = Evaluacion(
        tenant_id=tenant.id, materia_id=materia.id, cohorte_id=cohorte.id,
        tipo=EvaluacionTipo.coloquio, instancia="Col", dias_disponibles=3,
        fecha_inicio=datetime.now(timezone.utc), cupos_por_dia=2,
    )
    db_session.add(ev)
    await db_session.flush()

    reserva = ReservaEvaluacion(
        tenant_id=tenant.id,
        evaluacion_id=ev.id,
        alumno_id=usuario.id,
        fecha_hora=datetime.now(timezone.utc),
    )
    db_session.add(reserva)
    await db_session.flush()

    assert reserva.id is not None
    assert reserva.estado == ReservaEstado.activa
    assert reserva.deleted_at is None


@pytest.mark.asyncio
async def test_resultado_evaluacion_construccion(db_session):
    """ResultadoEvaluacion se persiste con nota_final texto libre."""
    from app.models.evaluacion import Evaluacion, EvaluacionTipo, ResultadoEvaluacion

    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    usuario = await _make_usuario(db_session, tenant.id)

    ev = Evaluacion(
        tenant_id=tenant.id, materia_id=materia.id, cohorte_id=cohorte.id,
        tipo=EvaluacionTipo.coloquio, instancia="Col", dias_disponibles=3,
        fecha_inicio=datetime.now(timezone.utc), cupos_por_dia=2,
    )
    db_session.add(ev)
    await db_session.flush()

    resultado = ResultadoEvaluacion(
        tenant_id=tenant.id,
        evaluacion_id=ev.id,
        alumno_id=usuario.id,
        nota_final="Aprobado",
    )
    db_session.add(resultado)
    await db_session.flush()

    assert resultado.id is not None
    assert resultado.nota_final == "Aprobado"
    assert resultado.deleted_at is None


# Triangulación: enum EvaluacionTipo cubre los cuatro valores
def test_evaluacion_tipo_enum_valores():
    from app.models.evaluacion import EvaluacionTipo
    assert EvaluacionTipo.parcial.value == "Parcial"
    assert EvaluacionTipo.tp.value == "TP"
    assert EvaluacionTipo.coloquio.value == "Coloquio"
    assert EvaluacionTipo.recuperatorio.value == "Recuperatorio"


# Triangulación: enum ReservaEstado
def test_reserva_estado_enum_valores():
    from app.models.evaluacion import ReservaEstado
    assert ReservaEstado.activa.value == "Activa"
    assert ReservaEstado.cancelada.value == "Cancelada"
