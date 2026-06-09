"""
tests/test_evaluacion_repo.py — TDD tests para EvaluacionRepository (C-14).

Strict TDD:
  Task 7.2 — CRUD básico, aislamiento multi-tenant, get_for_update, get_metricas
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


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

async def _make_tenant(session, slug_prefix="er"):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"{slug_prefix}-{uuid.uuid4().hex[:8]}", nombre="Test ER", estado=TenantEstado.activo)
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


async def _make_evaluacion(session, tenant_id, materia_id, cohorte_id, cupos_por_dia=3, dias=5):
    from app.models.evaluacion import Evaluacion, EvaluacionTipo
    ev = Evaluacion(
        tenant_id=tenant_id,
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        tipo=EvaluacionTipo.coloquio,
        instancia=f"Col-{uuid.uuid4().hex[:4]}",
        dias_disponibles=dias,
        fecha_inicio=datetime.now(timezone.utc),
        cupos_por_dia=cupos_por_dia,
    )
    session.add(ev)
    await session.flush()
    return ev


# ---------------------------------------------------------------------------
# Task 7.2 — RED → GREEN: CRUD básico
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_evaluacion_repo_add_and_get(db_session):
    """EvaluacionRepository.add + get_by_id funciona correctamente."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    ev = await _make_evaluacion(db_session, tenant.id, materia.id, cohorte.id)
    await db_session.commit()

    from app.repositories.evaluacion_repo import EvaluacionRepository
    repo = EvaluacionRepository(db_session, tenant.id)
    found = await repo.get_by_id(ev.id)

    assert found is not None
    assert found.id == ev.id
    assert found.instancia == ev.instancia


@pytest.mark.asyncio
async def test_evaluacion_repo_aislamiento_multitenant(db_session):
    """EvaluacionRepository no filtra evaluaciones de otro tenant."""
    tenant_a = await _make_tenant(db_session, "ta")
    tenant_b = await _make_tenant(db_session, "tb")

    materia_a = await _make_materia(db_session, tenant_a.id)
    carrera_a = await _make_carrera(db_session, tenant_a.id)
    cohorte_a = await _make_cohorte(db_session, tenant_a.id, carrera_a.id)
    ev_a = await _make_evaluacion(db_session, tenant_a.id, materia_a.id, cohorte_a.id)
    await db_session.commit()

    from app.repositories.evaluacion_repo import EvaluacionRepository
    # Repositorio del tenant_b no debe ver la evaluacion del tenant_a
    repo_b = EvaluacionRepository(db_session, tenant_b.id)
    not_found = await repo_b.get_by_id(ev_a.id)

    assert not_found is None


@pytest.mark.asyncio
async def test_evaluacion_repo_get_for_update(db_session):
    """get_for_update retorna la evaluacion con lock dentro de transacción."""
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    ev = await _make_evaluacion(db_session, tenant.id, materia.id, cohorte.id)
    await db_session.commit()

    from app.repositories.evaluacion_repo import EvaluacionRepository
    repo = EvaluacionRepository(db_session, tenant.id)
    locked = await repo.get_for_update(ev.id)

    assert locked is not None
    assert locked.id == ev.id


@pytest.mark.asyncio
async def test_evaluacion_repo_get_metricas_con_datos(db_session):
    """get_metricas retorna contadores correctos con datos conocidos."""
    from app.models.evaluacion import EvaluacionAlumno, ReservaEvaluacion, ReservaEstado, ResultadoEvaluacion

    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    ev = await _make_evaluacion(db_session, tenant.id, materia.id, cohorte.id)
    alumno1 = await _make_usuario(db_session, tenant.id)
    alumno2 = await _make_usuario(db_session, tenant.id)

    # Habilitar 2 alumnos
    db_session.add(EvaluacionAlumno(
        tenant_id=tenant.id, evaluacion_id=ev.id, alumno_id=alumno1.id
    ))
    db_session.add(EvaluacionAlumno(
        tenant_id=tenant.id, evaluacion_id=ev.id, alumno_id=alumno2.id
    ))

    # Una reserva activa
    db_session.add(ReservaEvaluacion(
        tenant_id=tenant.id, evaluacion_id=ev.id, alumno_id=alumno1.id,
        fecha_hora=datetime.now(timezone.utc), estado=ReservaEstado.activa,
    ))

    # Un resultado
    db_session.add(ResultadoEvaluacion(
        tenant_id=tenant.id, evaluacion_id=ev.id, alumno_id=alumno1.id,
        nota_final="8",
    ))
    await db_session.commit()

    from app.repositories.evaluacion_repo import EvaluacionRepository
    repo = EvaluacionRepository(db_session, tenant.id)
    metricas = await repo.get_metricas()

    assert metricas["convocatorias_activas"] == 1
    assert metricas["total_alumnos_convocados"] == 2
    assert metricas["reservas_activas"] == 1
    assert metricas["notas_registradas"] == 1


@pytest.mark.asyncio
async def test_evaluacion_repo_get_metricas_sin_datos(db_session):
    """get_metricas retorna ceros cuando no hay convocatorias."""
    tenant = await _make_tenant(db_session)
    await db_session.commit()

    from app.repositories.evaluacion_repo import EvaluacionRepository
    repo = EvaluacionRepository(db_session, tenant.id)
    metricas = await repo.get_metricas()

    assert metricas["convocatorias_activas"] == 0
    assert metricas["total_alumnos_convocados"] == 0
    assert metricas["reservas_activas"] == 0
    assert metricas["notas_registradas"] == 0
