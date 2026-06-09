"""
tests/test_coloquio_service.py — TDD tests para ColoquioService (C-14).

Strict TDD:
  Task 8.1 — cupos: reserva exitosa, cupo=0→409, dos reservas con cupo=1
  Task 8.2 — habilitación: alumno no habilitado→403, alumno de otra convocatoria
  Task 8.3 — métricas: convocados/reservas/cupos coherentes
  Task 8.4 — resultados: registro exitoso, duplicado→409, modificación
  Task 8.5 — cierre: cancela reservas activas, soft-delete convocatoria
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from fastapi import HTTPException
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

async def _make_tenant(session, prefix="cs"):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"{prefix}-{uuid.uuid4().hex[:8]}", nombre="Test", estado=TenantEstado.activo)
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
        tenant_id=tenant_id, codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera", estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    from datetime import date
    c = Cohorte(
        tenant_id=tenant_id, carrera_id=carrera_id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2026,
        vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_usuario(session, tenant_id):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


async def _setup_base(session, cupos_por_dia=2, dias=3, prefix="cs"):
    """Crea tenant, materia, carrera, cohorte y retorna IDs."""
    tenant = await _make_tenant(session, prefix)
    materia = await _make_materia(session, tenant.id)
    carrera = await _make_carrera(session, tenant.id)
    cohorte = await _make_cohorte(session, tenant.id, carrera.id)
    actor = await _make_usuario(session, tenant.id)
    return tenant, materia, cohorte, actor


async def _crear_convocatoria(session, tenant, materia, cohorte, actor, cupos_por_dia=2, dias=3):
    from app.schemas.coloquio import ConvocatoriaCreate
    from app.services.coloquio_service import ColoquioService

    service = ColoquioService(session, tenant.id)
    data = ConvocatoriaCreate(
        materia_id=materia.id,
        cohorte_id=cohorte.id,
        instancia="Coloquio Test",
        dias_disponibles=dias,
        fecha_inicio=datetime.now(timezone.utc),
        cupos_por_dia=cupos_por_dia,
    )
    convocatoria = await service.crear_convocatoria(data=data, actor_id=actor.id)
    await session.commit()
    return convocatoria, service


async def _habilitar_alumno(session, tenant_id, evaluacion_id, alumno_id):
    from app.repositories.evaluacion_alumno_repo import EvaluacionAlumnoRepository
    repo = EvaluacionAlumnoRepository(session)
    await repo.importar(evaluacion_id, [alumno_id], tenant_id)
    await session.flush()


# ---------------------------------------------------------------------------
# Task 8.1 — cupos
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_reservar_turno_con_cupo_disponible(db_session):
    """Reserva exitosa cuando hay cupos disponibles."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, cupos_por_dia=2, dias=3)
    alumno = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)
    await _habilitar_alumno(db_session, tenant.id, convocatoria.id, alumno.id)
    await db_session.commit()

    reserva = await service.reservar_turno(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno.id,
        fecha_hora=datetime.now(timezone.utc),
        actor_id=actor.id,
    )
    await db_session.commit()

    assert reserva.id is not None
    assert str(reserva.alumno_id) == str(alumno.id)
    assert reserva.estado.value == "Activa"


@pytest.mark.asyncio
async def test_reservar_turno_cupo_cero_retorna_409(db_session):
    """Reserva cuando cupos = 0 lanza HTTPException 409."""
    # cupos_por_dia=1, dias=1 → total_cupos=1
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="c409")
    alumno1 = await _make_usuario(db_session, tenant.id)
    alumno2 = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(
        db_session, tenant, materia, cohorte, actor, cupos_por_dia=1, dias=1
    )

    # Habilitar ambos alumnos
    await _habilitar_alumno(db_session, tenant.id, convocatoria.id, alumno1.id)
    await _habilitar_alumno(db_session, tenant.id, convocatoria.id, alumno2.id)
    await db_session.commit()

    # Primer alumno reserva (ocupa el único cupo)
    await service.reservar_turno(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno1.id,
        fecha_hora=datetime.now(timezone.utc),
        actor_id=actor.id,
    )
    await db_session.commit()

    # Segundo alumno intenta reservar → 409
    with pytest.raises(HTTPException) as exc:
        await service.reservar_turno(
            evaluacion_id=convocatoria.id,
            alumno_id=alumno2.id,
            fecha_hora=datetime.now(timezone.utc),
            actor_id=actor.id,
        )
    assert exc.value.status_code == 409
    assert "cupos" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_reservar_dos_veces_mismo_alumno_cupo_1_retorna_409(db_session):
    """El mismo alumno no puede tener dos reservas activas en la misma convocatoria."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="cdup")
    alumno = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(
        db_session, tenant, materia, cohorte, actor, cupos_por_dia=5, dias=3
    )
    await _habilitar_alumno(db_session, tenant.id, convocatoria.id, alumno.id)
    await db_session.commit()

    # Primera reserva: OK
    await service.reservar_turno(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno.id,
        fecha_hora=datetime.now(timezone.utc),
        actor_id=actor.id,
    )
    await db_session.commit()

    # Segunda reserva del mismo alumno: 409 duplicado
    with pytest.raises(HTTPException) as exc:
        await service.reservar_turno(
            evaluacion_id=convocatoria.id,
            alumno_id=alumno.id,
            fecha_hora=datetime.now(timezone.utc),
            actor_id=actor.id,
        )
    assert exc.value.status_code == 409


# ---------------------------------------------------------------------------
# Task 8.2 — habilitación
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_alumno_no_habilitado_retorna_403(db_session):
    """Alumno no importado en la convocatoria no puede reservar → 403."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="cnohab")
    alumno_no_habilitado = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(
        db_session, tenant, materia, cohorte, actor
    )
    await db_session.commit()

    with pytest.raises(HTTPException) as exc:
        await service.reservar_turno(
            evaluacion_id=convocatoria.id,
            alumno_id=alumno_no_habilitado.id,
            fecha_hora=datetime.now(timezone.utc),
            actor_id=actor.id,
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_alumno_habilitado_en_otra_convocatoria_no_puede_reservar_en_esta(db_session):
    """Alumno habilitado en conv-A no puede reservar en conv-B → 403."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="cotrac")
    alumno = await _make_usuario(db_session, tenant.id)

    conv_a, service_a = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)
    conv_b, service_b = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)

    # Habilitamos SOLO en conv_a
    await _habilitar_alumno(db_session, tenant.id, conv_a.id, alumno.id)
    await db_session.commit()

    # Intento de reservar en conv_b → 403
    with pytest.raises(HTTPException) as exc:
        await service_b.reservar_turno(
            evaluacion_id=conv_b.id,
            alumno_id=alumno.id,
            fecha_hora=datetime.now(timezone.utc),
            actor_id=actor.id,
        )
    assert exc.value.status_code == 403


# ---------------------------------------------------------------------------
# Task 8.3 — métricas
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_metricas_coherentes(db_session):
    """get_metricas retorna valores coherentes tras importar, reservar y cancelar."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="cmet")
    alumno1 = await _make_usuario(db_session, tenant.id)
    alumno2 = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(
        db_session, tenant, materia, cohorte, actor, cupos_por_dia=5, dias=3
    )
    # Importar 2 alumnos
    await service.importar_alumnos(
        evaluacion_id=convocatoria.id,
        alumno_ids=[alumno1.id, alumno2.id],
        actor_id=actor.id,
    )
    await db_session.commit()

    metricas_antes = await service.get_metricas()
    assert metricas_antes.total_alumnos_convocados == 2
    assert metricas_antes.reservas_activas == 0

    # Alumno1 reserva
    reserva = await service.reservar_turno(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno1.id,
        fecha_hora=datetime.now(timezone.utc),
        actor_id=actor.id,
    )
    await db_session.commit()

    metricas_reservado = await service.get_metricas()
    assert metricas_reservado.reservas_activas == 1

    # Alumno1 cancela su reserva
    await service.cancelar_reserva(reserva_id=reserva.id, alumno_id=alumno1.id)
    await db_session.commit()

    metricas_cancelado = await service.get_metricas()
    assert metricas_cancelado.reservas_activas == 0
    # Cupos libres calculados = dias * cupos_por_dia - activas = 3*5 - 0 = 15
    # (verificado via convocatoria)
    conv_out = await service.get_convocatoria(convocatoria.id)
    assert conv_out.cupos_libres == 15


# ---------------------------------------------------------------------------
# Task 8.4 — resultados
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_registrar_resultado_exitoso(db_session):
    """Registro de resultado crea ResultadoEvaluacion correctamente."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="cres")
    alumno = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)
    await db_session.commit()

    resultado = await service.registrar_resultado(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno.id,
        nota_final="9",
        actor_id=actor.id,
    )
    await db_session.commit()

    assert resultado.id is not None
    assert resultado.nota_final == "9"
    assert str(resultado.alumno_id) == str(alumno.id)


@pytest.mark.asyncio
async def test_resultado_duplicado_retorna_409(db_session):
    """Intentar registrar un segundo resultado para el mismo par retorna 409."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="crdup")
    alumno = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)
    await db_session.commit()

    await service.registrar_resultado(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno.id,
        nota_final="8",
        actor_id=actor.id,
    )
    await db_session.commit()

    with pytest.raises(HTTPException) as exc:
        await service.registrar_resultado(
            evaluacion_id=convocatoria.id,
            alumno_id=alumno.id,
            nota_final="10",
            actor_id=actor.id,
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_modificar_resultado_actualiza_nota(db_session):
    """modificar_resultado cambia la nota_final del resultado existente."""
    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="crmod")
    alumno = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)
    await db_session.commit()

    resultado = await service.registrar_resultado(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno.id,
        nota_final="6",
        actor_id=actor.id,
    )
    await db_session.commit()

    modificado = await service.modificar_resultado(
        resultado_id=resultado.id,
        nota_final="Aprobado",
        actor_id=actor.id,
    )
    await db_session.commit()

    assert modificado.nota_final == "Aprobado"
    assert modificado.id == resultado.id


# ---------------------------------------------------------------------------
# Task 8.5 — cierre de convocatoria
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cerrar_convocatoria_cancela_reservas_activas(db_session):
    """Al cerrar convocatoria todas las reservas activas quedan Canceladas."""
    from app.models.evaluacion import ReservaEstado
    from sqlalchemy import select
    from app.models.evaluacion import ReservaEvaluacion

    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="cclose")
    alumno1 = await _make_usuario(db_session, tenant.id)
    alumno2 = await _make_usuario(db_session, tenant.id)

    convocatoria, service = await _crear_convocatoria(
        db_session, tenant, materia, cohorte, actor, cupos_por_dia=5, dias=3
    )
    await _habilitar_alumno(db_session, tenant.id, convocatoria.id, alumno1.id)
    await _habilitar_alumno(db_session, tenant.id, convocatoria.id, alumno2.id)
    await db_session.commit()

    await service.reservar_turno(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno1.id,
        fecha_hora=datetime.now(timezone.utc),
        actor_id=actor.id,
    )
    await service.reservar_turno(
        evaluacion_id=convocatoria.id,
        alumno_id=alumno2.id,
        fecha_hora=datetime.now(timezone.utc),
        actor_id=actor.id,
    )
    await db_session.commit()

    await service.cerrar_convocatoria(evaluacion_id=convocatoria.id, actor_id=actor.id)
    await db_session.commit()

    # Verificar que todas las reservas quedan Canceladas
    result = await db_session.execute(
        select(ReservaEvaluacion).where(
            ReservaEvaluacion.evaluacion_id == convocatoria.id
        )
    )
    reservas = list(result.scalars().all())
    assert all(r.estado == ReservaEstado.cancelada for r in reservas)


@pytest.mark.asyncio
async def test_cerrar_convocatoria_soft_delete(db_session):
    """Al cerrar convocatoria la Evaluacion queda soft-deleted (deleted_at != None)."""
    from sqlalchemy import select
    from app.models.evaluacion import Evaluacion

    tenant, materia, cohorte, actor = await _setup_base(db_session, prefix="csd")
    convocatoria, service = await _crear_convocatoria(db_session, tenant, materia, cohorte, actor)
    await db_session.commit()

    await service.cerrar_convocatoria(evaluacion_id=convocatoria.id, actor_id=actor.id)
    await db_session.commit()

    # Buscar sin filtro de deleted_at para verificar soft-delete
    result = await db_session.execute(
        select(Evaluacion).where(Evaluacion.id == convocatoria.id)
    )
    ev = result.scalar_one_or_none()
    assert ev is not None
    assert ev.deleted_at is not None

    # El repo normal ya no la ve (soft-delete filtrado)
    from app.repositories.evaluacion_repo import EvaluacionRepository
    repo = EvaluacionRepository(db_session, tenant.id)
    not_found = await repo.get_by_id(convocatoria.id)
    assert not_found is None
