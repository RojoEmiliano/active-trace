"""
tests/test_comunicacion_service.py — TDD tests para ComunicacionService (C-12).

Strict TDD:
  Task 7.1 — preview variables sustituidas (integración con DB)
  Task 7.2 — preview variable inválida → HTTPException 422
  Task 7.3 — encolar_lote crea N comunicaciones + mismo lote_id
  Task 7.4 — máquina de estados: transiciones válidas e inválidas
  Task 7.5 — aprobar_lote pasa a Enviando / cancelar_lote pasa a Cancelado
  Task 7.6 — aprobacion_individual no afecta resto del lote
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers de limpieza ENUM (mismo patrón que test_analisis_router.py)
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
# Helpers de datos de prueba
# ---------------------------------------------------------------------------

async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"cs-{uuid.uuid4().hex[:8]}", nombre="Test CS", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre="Programacion I",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    from datetime import date
    c = Cohorte(
        tenant_id=tenant_id, carrera_id=carrera_id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id, codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera", estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_version_padron(session, tenant_id, materia_id, cohorte_id, cargado_por_id):
    from datetime import datetime, UTC
    from app.models.version_padron import VersionPadron
    vp = VersionPadron(
        tenant_id=tenant_id,
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        cargado_por=cargado_por_id,
        cargado_at=datetime.now(UTC),
        activa=True,
    )
    session.add(vp)
    await session.flush()
    return vp


async def _make_entrada(session, tenant_id, version_id, nombre="Juan", apellidos="Perez", comision="A"):
    from app.core.security import compute_email_lookup_hash
    from app.models.entrada_padron import EntradaPadron
    email = f"alumno-{uuid.uuid4().hex[:8]}@test.com"
    e = EntradaPadron(
        tenant_id=tenant_id,
        version_id=version_id,
        nombre=nombre,
        apellidos=apellidos,
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        comision=comision,
    )
    session.add(e)
    await session.flush()
    return e


async def _make_usuario(session, tenant_id):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"prof-{uuid.uuid4().hex[:8]}@t.com"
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
# Task 7.1 — RED → GREEN: preview_variables_sustituidas
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_preview_variables_sustituidas(db_session):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    usuario = await _make_usuario(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id, cohorte.id, usuario.id)
    entrada = await _make_entrada(db_session, tenant.id, vp.id, nombre="Ana", apellidos="Lopez", comision="B")
    await db_session.commit()

    from app.services.comunicacion_service import ComunicacionService
    service = ComunicacionService(db_session, tenant.id)
    resultado = await service.generar_preview(
        plantilla_asunto="Recordatorio para {{nombre_alumno}}",
        plantilla_cuerpo="Hola {{nombre_alumno}}, estas atrasado en {{materia}} comision {{comision}}.",
        alumno_ids=[entrada.id],
        materia_id=materia.id,
    )

    assert resultado.total == 1
    item = resultado.items[0]
    assert item.alumno_id == entrada.id
    assert "Ana Lopez" in item.asunto_renderizado
    assert "Programacion I" in item.cuerpo_renderizado
    assert "B" in item.cuerpo_renderizado
    assert "{{" not in item.cuerpo_renderizado


# ---------------------------------------------------------------------------
# Task 7.2 — RED → GREEN: preview variable inválida → HTTPException 422
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_preview_variable_invalida_retorna_422(db_session):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)

    from app.services.comunicacion_service import ComunicacionService
    service = ComunicacionService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.generar_preview(
            plantilla_asunto="Hola {{nombre_alumno}}",
            plantilla_cuerpo="Tu legajo es {{legajo_alumno}}",
            alumno_ids=[uuid.uuid4()],
            materia_id=materia.id,
        )

    assert exc_info.value.status_code == 422
    assert "legajo_alumno" in str(exc_info.value.detail)


# Triangulación: variable inválida en asunto también falla
@pytest.mark.asyncio
async def test_preview_variable_invalida_en_asunto(db_session):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)

    from app.services.comunicacion_service import ComunicacionService
    service = ComunicacionService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.generar_preview(
            plantilla_asunto="Tu dni es {{dni_alumno}}",
            plantilla_cuerpo="Hola {{nombre_alumno}}",
            alumno_ids=[uuid.uuid4()],
            materia_id=materia.id,
        )

    assert exc_info.value.status_code == 422
    assert "dni_alumno" in str(exc_info.value.detail)


# ---------------------------------------------------------------------------
# Task 7.3 — RED → GREEN + TRIANGULATE: encolar_lote
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_encolar_lote_crea_N_comunicaciones(db_session):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    usuario = await _make_usuario(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id, cohorte.id, usuario.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="Ana", apellidos="L")
    e2 = await _make_entrada(db_session, tenant.id, vp.id, nombre="Bob", apellidos="M")
    e3 = await _make_entrada(db_session, tenant.id, vp.id, nombre="Car", apellidos="N")
    await db_session.commit()

    from app.services.comunicacion_service import ComunicacionService
    service = ComunicacionService(db_session, tenant.id)
    lote_id = await service.encolar_lote(
        enviado_por_id=usuario.id,
        materia_id=materia.id,
        alumno_ids=[e1.id, e2.id, e3.id],
        plantilla_asunto="Recordatorio {{materia}}",
        plantilla_cuerpo="Hola {{nombre_alumno}}",
    )
    await db_session.commit()

    from sqlalchemy import select
    from app.models.comunicacion import Comunicacion, ComunicacionEstado
    result = await db_session.execute(
        select(Comunicacion).where(
            Comunicacion.tenant_id == tenant.id,
            Comunicacion.lote_id == lote_id,
        )
    )
    comunicaciones = list(result.scalars().all())

    assert len(comunicaciones) == 3
    for c in comunicaciones:
        assert c.estado == ComunicacionEstado.pendiente


@pytest.mark.asyncio
async def test_encolar_lote_mismo_lote_id(db_session):
    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    usuario = await _make_usuario(db_session, tenant.id)
    vp = await _make_version_padron(db_session, tenant.id, materia.id, cohorte.id, usuario.id)
    e1 = await _make_entrada(db_session, tenant.id, vp.id, nombre="X", apellidos="Y")
    e2 = await _make_entrada(db_session, tenant.id, vp.id, nombre="A", apellidos="B")
    await db_session.commit()

    from app.services.comunicacion_service import ComunicacionService
    service = ComunicacionService(db_session, tenant.id)
    lote_id = await service.encolar_lote(
        enviado_por_id=usuario.id,
        materia_id=materia.id,
        alumno_ids=[e1.id, e2.id],
        plantilla_asunto="Hola",
        plantilla_cuerpo="Cuerpo {{nombre_alumno}}",
    )
    await db_session.commit()

    from sqlalchemy import select
    from app.models.comunicacion import Comunicacion
    result = await db_session.execute(
        select(Comunicacion).where(Comunicacion.lote_id == lote_id)
    )
    comunicaciones = list(result.scalars().all())
    # Todos tienen el mismo lote_id
    assert all(c.lote_id == lote_id for c in comunicaciones)
    assert len({c.lote_id for c in comunicaciones}) == 1


# ---------------------------------------------------------------------------
# Task 7.4 — RED → GREEN + TRIANGULATE: máquina de estados
# ---------------------------------------------------------------------------

def test_maquina_estados_transicion_valida_pendiente_a_cancelado():
    from app.models.comunicacion import ComunicacionEstado, transicion_es_valida
    assert transicion_es_valida(ComunicacionEstado.pendiente, ComunicacionEstado.cancelado) is True


def test_maquina_estados_transicion_valida_enviando_a_enviado():
    from app.models.comunicacion import ComunicacionEstado, transicion_es_valida
    assert transicion_es_valida(ComunicacionEstado.enviando, ComunicacionEstado.enviado) is True


def test_maquina_estados_transicion_valida_enviando_a_fallido():
    from app.models.comunicacion import ComunicacionEstado, transicion_es_valida
    assert transicion_es_valida(ComunicacionEstado.enviando, ComunicacionEstado.fallido) is True


def test_maquina_estados_transicion_invalida_enviado_a_cancelado():
    from app.models.comunicacion import ComunicacionEstado, transicion_es_valida
    assert transicion_es_valida(ComunicacionEstado.enviado, ComunicacionEstado.cancelado) is False


def test_maquina_estados_transicion_invalida_cancelado_a_enviando():
    from app.models.comunicacion import ComunicacionEstado, transicion_es_valida
    assert transicion_es_valida(ComunicacionEstado.cancelado, ComunicacionEstado.enviando) is False


def test_validar_transicion_lanza_error_en_transicion_invalida(db_session):
    from app.models.comunicacion import Comunicacion, ComunicacionEstado
    from app.services.comunicacion_service import ComunicacionService, InvalidStateTransitionError

    c = Comunicacion()
    c.estado = ComunicacionEstado.enviado

    service = ComunicacionService(db_session, uuid.uuid4())
    with pytest.raises(InvalidStateTransitionError):
        service._validar_transicion(c, ComunicacionEstado.cancelado)


# ---------------------------------------------------------------------------
# Task 7.5 — RED → GREEN + TRIANGULATE: aprobar/cancelar lote
# ---------------------------------------------------------------------------

async def _create_lote_pendiente(session, tenant_id, n=2):
    materia = await _make_materia(session, tenant_id)
    carrera = await _make_carrera(session, tenant_id)
    cohorte = await _make_cohorte(session, tenant_id, carrera.id)
    usuario = await _make_usuario(session, tenant_id)
    vp = await _make_version_padron(session, tenant_id, materia.id, cohorte.id, usuario.id)
    entradas = [
        await _make_entrada(session, tenant_id, vp.id, nombre=f"A{i}", apellidos="X")
        for i in range(n)
    ]
    await session.commit()

    from app.services.comunicacion_service import ComunicacionService
    service = ComunicacionService(session, tenant_id)
    lote_id = await service.encolar_lote(
        enviado_por_id=usuario.id,
        materia_id=materia.id,
        alumno_ids=[e.id for e in entradas],
        plantilla_asunto="Hola",
        plantilla_cuerpo="Cuerpo {{nombre_alumno}}",
    )
    await session.commit()
    return lote_id, service


@pytest.mark.asyncio
async def test_aprobar_lote_pasa_a_enviando(db_session):
    tenant = await _make_tenant(db_session)
    lote_id, service = await _create_lote_pendiente(db_session, tenant.id, n=2)

    afectados = await service.aprobar_lote(lote_id, "aprobar")
    await db_session.commit()

    from sqlalchemy import select
    from app.models.comunicacion import Comunicacion, ComunicacionEstado
    result = await db_session.execute(
        select(Comunicacion).where(Comunicacion.lote_id == lote_id)
    )
    comunicaciones = list(result.scalars().all())
    assert afectados == 2
    assert all(c.estado == ComunicacionEstado.enviando for c in comunicaciones)


@pytest.mark.asyncio
async def test_cancelar_lote_pasa_a_cancelado(db_session):
    tenant = await _make_tenant(db_session)
    lote_id, service = await _create_lote_pendiente(db_session, tenant.id, n=3)

    afectados = await service.aprobar_lote(lote_id, "cancelar")
    await db_session.commit()

    from sqlalchemy import select
    from app.models.comunicacion import Comunicacion, ComunicacionEstado
    result = await db_session.execute(
        select(Comunicacion).where(Comunicacion.lote_id == lote_id)
    )
    comunicaciones = list(result.scalars().all())
    assert afectados == 3
    assert all(c.estado == ComunicacionEstado.cancelado for c in comunicaciones)


# ---------------------------------------------------------------------------
# Task 7.6 — RED → GREEN: aprobación individual no afecta resto del lote
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_aprobacion_individual_no_afecta_resto_del_lote(db_session):
    tenant = await _make_tenant(db_session)
    lote_id, service = await _create_lote_pendiente(db_session, tenant.id, n=3)

    # Obtener los mensajes del lote
    from sqlalchemy import select
    from app.models.comunicacion import Comunicacion, ComunicacionEstado
    result = await db_session.execute(
        select(Comunicacion).where(Comunicacion.lote_id == lote_id)
    )
    comunicaciones = list(result.scalars().all())
    assert len(comunicaciones) == 3

    # Cancelar solo el primer mensaje
    await service.gestionar_individual(comunicaciones[0].id, "cancelar")
    await db_session.commit()

    # Verificar que solo ese cambió
    await db_session.refresh(comunicaciones[0])
    await db_session.refresh(comunicaciones[1])
    await db_session.refresh(comunicaciones[2])

    assert comunicaciones[0].estado == ComunicacionEstado.cancelado
    assert comunicaciones[1].estado == ComunicacionEstado.pendiente
    assert comunicaciones[2].estado == ComunicacionEstado.pendiente
