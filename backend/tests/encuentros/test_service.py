"""
tests/encuentros/test_service.py — TDD tests para EncuentroService (C-13).

Strict TDD:
  Task 8.1:
  - test_crear_slot_recurrente_genera_N_instancias (RN-13)
  - test_crear_slot_unico_genera_exactamente_una_instancia
  - test_video_url_rechazado_sin_estado_realizado
  - test_cant_semanas_fuera_de_rango_es_rechazado
  - test_instancias_fechas_correctas_semanales
  - test_tenant_isolation_instancias
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, UTC

import pytest
import pytest_asyncio
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# ENUM isolation helpers (patrón _drop_all_clean)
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
# Helpers de datos
# ---------------------------------------------------------------------------

async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"enc-{uuid.uuid4().hex[:8]}", nombre="Test Enc", estado=TenantEstado.activo)
    session.add(t)
    await session.flush()
    return t


async def _make_usuario(session, tenant_id):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"),
        tenant_id=tenant_id,
    )
    session.add(u)
    await session.flush()
    return u


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id, codigo=f"C{uuid.uuid4().hex[:4]}",
        nombre="Carrera", estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_rol(session, tenant_id, nombre="PROFESOR"):
    from app.models.rol import Rol
    r = Rol(tenant_id=tenant_id, nombre=nombre)
    session.add(r)
    await session.flush()
    return r


async def _make_asignacion(session, tenant_id, usuario_id, rol_id):
    from app.models.asignacion import Asignacion
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol_id,
        desde=date.today(),
    )
    session.add(a)
    await session.flush()
    return a


async def _make_full_context(session):
    """Crea tenant + usuario + rol + asignacion. Retorna (tenant, usuario, asignacion)."""
    tenant = await _make_tenant(session)
    usuario = await _make_usuario(session, tenant.id)
    rol = await _make_rol(session, tenant.id)
    asignacion = await _make_asignacion(session, tenant.id, usuario.id, rol.id)
    await session.commit()
    return tenant, usuario, asignacion


# ---------------------------------------------------------------------------
# Task 8.1 — Generación de N instancias con fechas correctas (RN-13)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_crear_slot_recurrente_genera_N_instancias(db_session):
    """Safety net: RED → GREEN — slot recurrente crea N instancias."""
    tenant, usuario, asignacion = await _make_full_context(db_session)

    from app.schemas.encuentro import SlotEncuentroCreate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro, EstadoInstancia

    data = SlotEncuentroCreate(
        asignacion_id=asignacion.id,
        tipo=TipoEncuentro.sincronico,
        modalidad=ModalidadEncuentro.virtual,
        cant_semanas=4,
        fecha_inicio=date(2026, 3, 2),
        duracion_minutos=60,
        titulo="Encuentro Semanal",
    )
    service = EncuentroService(db_session, tenant.id)
    slot, instancias = await service.crear_slot_recurrente(data, actor_id=usuario.id)
    await db_session.commit()

    assert slot.asignacion_id == asignacion.id
    assert len(instancias) == 4

    # Todas en estado Programado
    for inst in instancias:
        assert inst.estado == EstadoInstancia.programado
        assert inst.tenant_id == tenant.id


@pytest.mark.asyncio
async def test_instancias_fechas_correctas_semanales(db_session):
    """Triangulación — las fechas avanzan 1 semana por instancia."""
    tenant, usuario, asignacion = await _make_full_context(db_session)

    from app.schemas.encuentro import SlotEncuentroCreate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    data = SlotEncuentroCreate(
        asignacion_id=asignacion.id,
        tipo=TipoEncuentro.sincronico,
        modalidad=ModalidadEncuentro.virtual,
        cant_semanas=3,
        fecha_inicio=date(2026, 3, 2),  # lunes
        duracion_minutos=90,
        titulo="Test Fechas",
    )
    service = EncuentroService(db_session, tenant.id)
    _slot, instancias = await service.crear_slot_recurrente(data, actor_id=usuario.id)
    await db_session.commit()

    fechas = [i.fecha_hora.date() for i in instancias]
    assert fechas[0] == date(2026, 3, 2)
    assert fechas[1] == date(2026, 3, 9)
    assert fechas[2] == date(2026, 3, 16)


# ---------------------------------------------------------------------------
# Task 8.1 — Encuentro único genera exactamente 1 instancia
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_crear_slot_unico_genera_exactamente_una_instancia(db_session):
    """RED → GREEN — encuentro único crea exactamente 1 instancia."""
    tenant, usuario, asignacion = await _make_full_context(db_session)

    from app.schemas.encuentro import SlotEncuentroCreate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro, EstadoInstancia

    data = SlotEncuentroCreate(
        asignacion_id=asignacion.id,
        tipo=TipoEncuentro.asincronico,
        modalidad=ModalidadEncuentro.presencial,
        cant_semanas=0,
        fecha_unica=date(2026, 4, 15),
        duracion_minutos=45,
        titulo="Clase única",
    )
    service = EncuentroService(db_session, tenant.id)
    _slot, instancias = await service.crear_slot_unico(data, actor_id=usuario.id)
    await db_session.commit()

    assert len(instancias) == 1
    assert instancias[0].fecha_hora.date() == date(2026, 4, 15)
    assert instancias[0].estado == EstadoInstancia.programado


@pytest.mark.asyncio
async def test_crear_slot_unico_fecha_correcta(db_session):
    """Triangulación — la fecha de la instancia única coincide con fecha_unica."""
    tenant, usuario, asignacion = await _make_full_context(db_session)

    from app.schemas.encuentro import SlotEncuentroCreate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    data = SlotEncuentroCreate(
        asignacion_id=asignacion.id,
        tipo=TipoEncuentro.sincronico,
        modalidad=ModalidadEncuentro.virtual,
        cant_semanas=0,
        fecha_unica=date(2026, 12, 25),
        duracion_minutos=30,
        titulo="Navidad",
    )
    service = EncuentroService(db_session, tenant.id)
    _slot, instancias = await service.crear_slot_unico(data, actor_id=usuario.id)

    assert instancias[0].fecha_hora.date() == date(2026, 12, 25)


# ---------------------------------------------------------------------------
# Task 8.1 — Validación video_url solo con estado Realizado
# ---------------------------------------------------------------------------

def test_video_url_rechazado_sin_estado_realizado():
    """RED → GREEN — video_url con estado Programado genera ValidationError."""
    from app.schemas.encuentro import InstanciaEncuentroUpdate
    from app.models.encuentros import EstadoInstancia

    with pytest.raises(ValidationError) as exc_info:
        InstanciaEncuentroUpdate(
            estado=EstadoInstancia.programado,
            video_url="https://ejemplo.com/video",
        )

    assert "video_url" in str(exc_info.value).lower() or "Realizado" in str(exc_info.value)


def test_video_url_aceptado_con_estado_realizado():
    """Triangulación — video_url con estado Realizado es válido."""
    from app.schemas.encuentro import InstanciaEncuentroUpdate
    from app.models.encuentros import EstadoInstancia

    schema = InstanciaEncuentroUpdate(
        estado=EstadoInstancia.realizado,
        video_url="https://ejemplo.com/video",
    )
    assert schema.video_url == "https://ejemplo.com/video"


def test_video_url_rechazado_sin_estado_cancelado():
    """Triangulación — video_url con estado Cancelado también falla."""
    from app.schemas.encuentro import InstanciaEncuentroUpdate
    from app.models.encuentros import EstadoInstancia

    with pytest.raises(ValidationError):
        InstanciaEncuentroUpdate(
            estado=EstadoInstancia.cancelado,
            video_url="https://ejemplo.com/video",
        )


# ---------------------------------------------------------------------------
# Task 8.1 — cant_semanas fuera de rango [0, 52]
# ---------------------------------------------------------------------------

def test_cant_semanas_negativo_es_rechazado():
    """RED → GREEN — cant_semanas negativo genera ValidationError."""
    from app.schemas.encuentro import SlotEncuentroCreate
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    with pytest.raises(ValidationError):
        SlotEncuentroCreate(
            asignacion_id=uuid.uuid4(),
            tipo=TipoEncuentro.sincronico,
            modalidad=ModalidadEncuentro.virtual,
            cant_semanas=-1,
            fecha_inicio=date.today(),
            duracion_minutos=60,
            titulo="Test",
        )


def test_cant_semanas_53_es_rechazado():
    """Triangulación — cant_semanas=53 genera ValidationError."""
    from app.schemas.encuentro import SlotEncuentroCreate
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    with pytest.raises(ValidationError):
        SlotEncuentroCreate(
            asignacion_id=uuid.uuid4(),
            tipo=TipoEncuentro.sincronico,
            modalidad=ModalidadEncuentro.virtual,
            cant_semanas=53,
            fecha_inicio=date.today(),
            duracion_minutos=60,
            titulo="Test",
        )


def test_cant_semanas_0_sin_fecha_unica_es_rechazado():
    """RED — cant_semanas=0 sin fecha_unica genera ValidationError."""
    from app.schemas.encuentro import SlotEncuentroCreate
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    with pytest.raises(ValidationError):
        SlotEncuentroCreate(
            asignacion_id=uuid.uuid4(),
            tipo=TipoEncuentro.sincronico,
            modalidad=ModalidadEncuentro.virtual,
            cant_semanas=0,
            duracion_minutos=60,
            titulo="Test",
        )


def test_cant_semanas_1_sin_fecha_inicio_es_rechazado():
    """Triangulación — cant_semanas>0 sin fecha_inicio genera ValidationError."""
    from app.schemas.encuentro import SlotEncuentroCreate
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    with pytest.raises(ValidationError):
        SlotEncuentroCreate(
            asignacion_id=uuid.uuid4(),
            tipo=TipoEncuentro.sincronico,
            modalidad=ModalidadEncuentro.virtual,
            cant_semanas=4,
            duracion_minutos=60,
            titulo="Test",
        )


# ---------------------------------------------------------------------------
# Task 8.1 — Tenant isolation en instancias
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_tenant_isolation_instancias(db_session):
    """Las instancias tienen el tenant_id correcto del servicio."""
    tenant, usuario, asignacion = await _make_full_context(db_session)

    from app.schemas.encuentro import SlotEncuentroCreate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro

    data = SlotEncuentroCreate(
        asignacion_id=asignacion.id,
        tipo=TipoEncuentro.sincronico,
        modalidad=ModalidadEncuentro.virtual,
        cant_semanas=2,
        fecha_inicio=date(2026, 5, 1),
        duracion_minutos=60,
        titulo="Tenant Test",
    )
    service = EncuentroService(db_session, tenant.id)
    slot, instancias = await service.crear_slot_recurrente(data, actor_id=usuario.id)
    await db_session.commit()

    assert slot.tenant_id == tenant.id
    for inst in instancias:
        assert inst.tenant_id == tenant.id


# ---------------------------------------------------------------------------
# Task 8.1 — Editar instancia
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_editar_instancia_cambia_estado(db_session):
    """RED → GREEN — editar estado de instancia."""
    tenant, usuario, asignacion = await _make_full_context(db_session)

    from app.schemas.encuentro import SlotEncuentroCreate, InstanciaEncuentroUpdate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro, EstadoInstancia

    # Crear slot con 1 instancia
    data = SlotEncuentroCreate(
        asignacion_id=asignacion.id,
        tipo=TipoEncuentro.sincronico,
        modalidad=ModalidadEncuentro.virtual,
        cant_semanas=1,
        fecha_inicio=date(2026, 3, 2),
        duracion_minutos=60,
        titulo="Editar Test",
    )
    service = EncuentroService(db_session, tenant.id)
    _slot, instancias = await service.crear_slot_recurrente(data, actor_id=usuario.id)
    await db_session.commit()

    # Editar la instancia — retorna ORM object
    update = InstanciaEncuentroUpdate(estado=EstadoInstancia.realizado)
    instancia_editada = await service.editar_instancia(instancias[0].id, update, actor_id=usuario.id)
    await db_session.commit()

    assert instancia_editada.estado == EstadoInstancia.realizado


@pytest.mark.asyncio
async def test_editar_instancia_otro_tenant_retorna_404(db_session):
    """Tenant isolation — instancia de otro tenant → 404."""
    tenant1, usuario1, asignacion1 = await _make_full_context(db_session)

    # Crear un segundo tenant
    from app.models.tenant import Tenant, TenantEstado
    t2 = Tenant(slug=f"t2-{uuid.uuid4().hex[:8]}", nombre="T2", estado=TenantEstado.activo)
    db_session.add(t2)
    await db_session.flush()
    usuario2 = await _make_usuario(db_session, t2.id)
    rol2 = await _make_rol(db_session, t2.id, "PROFESOR2")
    asignacion2 = await _make_asignacion(db_session, t2.id, usuario2.id, rol2.id)
    await db_session.commit()

    from app.schemas.encuentro import SlotEncuentroCreate, InstanciaEncuentroUpdate
    from app.services.encuentro_service import EncuentroService
    from app.models.encuentros import TipoEncuentro, ModalidadEncuentro, EstadoInstancia

    # Crear instancia en tenant1
    data = SlotEncuentroCreate(
        asignacion_id=asignacion1.id,
        tipo=TipoEncuentro.sincronico,
        modalidad=ModalidadEncuentro.virtual,
        cant_semanas=1,
        fecha_inicio=date(2026, 3, 2),
        duracion_minutos=60,
        titulo="T1",
    )
    service1 = EncuentroService(db_session, tenant1.id)
    _slot1, instancias = await service1.crear_slot_recurrente(data, actor_id=usuario1.id)
    await db_session.commit()

    # Intentar editar desde tenant2 — debe ser 404
    service2 = EncuentroService(db_session, t2.id)
    update = InstanciaEncuentroUpdate(estado=EstadoInstancia.cancelado)
    with pytest.raises(HTTPException) as exc_info:
        await service2.editar_instancia(instancias[0].id, update, actor_id=usuario2.id)

    assert exc_info.value.status_code == 404
