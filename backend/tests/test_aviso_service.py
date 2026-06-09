"""
tests/test_aviso_service.py — TDD tests para AvisoService (C-15).

Strict TDD (Tasks 6.1–6.9):
  6.1 RED→GREEN: test_crear_aviso_global_exitoso
  6.2 RED→GREEN+TRIANGULATE: test_crear_aviso_por_materia_sin_materia_id_falla
                              test_crear_aviso_por_cohorte_sin_cohorte_id_falla
  6.3 RED→GREEN: test_feed_excluye_fuera_de_vigencia
  6.4 RED→GREEN+TRIANGULATE: test_feed_alcance_por_rol_solo_para_rol_destino
                              test_feed_alcance_global_para_todos
  6.5 RED→GREEN: test_feed_excluye_aviso_ya_confirmado
  6.6 RED→GREEN: test_feed_sin_ack_requerido_siempre_visible
  6.7 RED→GREEN+TRIANGULATE: test_ack_crea_registro
                              test_ack_idempotente_no_duplica
  6.8 RED→GREEN: test_ack_en_aviso_sin_requiere_ack_falla_422
  6.9 RED→GREEN: test_contadores_derivados

Strict TDD (Tasks 8.1–8.2):
  8.1 RED→GREEN: test_audit_aviso_publicar_generado
  8.2 RED→GREEN: test_audit_aviso_ack_generado
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers de limpieza (patrón _drop_all_clean de test_comunicacion_service.py)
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
    t = Tenant(slug=f"av-{uuid.uuid4().hex[:8]}", nombre="Test Aviso", estado=TenantEstado.activo)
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


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre=f"Materia-{uuid.uuid4().hex[:4]}",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_cohorte(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from datetime import date
    carrera = Carrera(
        tenant_id=tenant_id,
        codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera",
        estado=CarreraEstado.activa,
    )
    session.add(carrera)
    await session.flush()
    cohorte = Cohorte(
        tenant_id=tenant_id,
        carrera_id=carrera.id,
        nombre=f"K{uuid.uuid4().hex[:4]}",
        anio=2025,
        vig_desde=date.today(),
        estado=CohorteEstado.activa,
    )
    session.add(cohorte)
    await session.flush()
    return cohorte


async def _make_rol(session, tenant_id, nombre):
    from app.models.rol import Rol
    rol = Rol(tenant_id=tenant_id, nombre=nombre)
    session.add(rol)
    await session.flush()
    return rol


async def _make_asignacion(session, tenant_id, usuario_id, rol_id,
                            cohorte_id=None, materia_id=None):
    from app.models.asignacion import Asignacion
    from datetime import date
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol_id,
        desde=date.today(),
    )
    if cohorte_id:
        a.cohorte_id = cohorte_id
    if materia_id:
        a.materia_id = materia_id
    session.add(a)
    await session.flush()
    return a


def _ahora():
    return datetime.now(timezone.utc)


def _hace_un_hora():
    return _ahora() - timedelta(hours=1)


def _en_una_hora():
    return _ahora() + timedelta(hours=1)


def _ayer():
    return _ahora() - timedelta(days=1)


def _manana():
    return _ahora() + timedelta(days=1)


async def _make_aviso(session, tenant_id, alcance="Global", **kwargs):
    """Crea un Aviso con valores por defecto razonables."""
    from app.models.aviso import Aviso, AvisoAlcance, AvisoSeveridad
    aviso = Aviso(
        tenant_id=tenant_id,
        titulo=kwargs.get("titulo", "Test Aviso"),
        cuerpo=kwargs.get("cuerpo", "Cuerpo de prueba"),
        alcance=AvisoAlcance(alcance),
        severidad=AvisoSeveridad.info,
        inicio_en=kwargs.get("inicio_en", _hace_un_hora()),
        fin_en=kwargs.get("fin_en", None),
        activo=kwargs.get("activo", True),
        requiere_ack=kwargs.get("requiere_ack", False),
        orden=kwargs.get("orden", 0),
        materia_id=kwargs.get("materia_id", None),
        cohorte_id=kwargs.get("cohorte_id", None),
        rol_destino=kwargs.get("rol_destino", None),
    )
    session.add(aviso)
    await session.flush()
    return aviso


# ---------------------------------------------------------------------------
# Task 6.1 — RED→GREEN: test_crear_aviso_global_exitoso
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_crear_aviso_global_exitoso(db_session):
    """Aviso con alcance=Global se crea y retorna id."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    from app.schemas.aviso import AvisoCreateSchema
    from app.services.aviso_service import AvisoService

    service = AvisoService(db_session, tenant.id)
    data = AvisoCreateSchema(
        titulo="Aviso Global",
        cuerpo="Cuerpo del aviso",
        alcance="Global",
        inicio_en=_ahora(),
    )
    result = await service.crear_aviso(actor_id=actor.id, data=data)

    assert result.id is not None
    assert result.titulo == "Aviso Global"
    assert result.alcance.value == "Global"
    assert result.activo is True
    assert result.tenant_id == tenant.id


# ---------------------------------------------------------------------------
# Task 6.2 — RED→GREEN+TRIANGULATE: validaciones por alcance
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_crear_aviso_por_materia_sin_materia_id_falla(db_session):
    """alcance=PorMateria sin materia_id → ValidationError (422)."""
    from pydantic import ValidationError
    from app.schemas.aviso import AvisoCreateSchema

    with pytest.raises(ValidationError) as exc_info:
        AvisoCreateSchema(
            titulo="Aviso PorMateria",
            cuerpo="Cuerpo",
            alcance="PorMateria",
            inicio_en=_ahora(),
            materia_id=None,  # explícitamente None
        )
    assert "materia_id" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_crear_aviso_por_cohorte_sin_cohorte_id_falla(db_session):
    """alcance=PorCohorte sin cohorte_id → ValidationError (422)."""
    from pydantic import ValidationError
    from app.schemas.aviso import AvisoCreateSchema

    with pytest.raises(ValidationError) as exc_info:
        AvisoCreateSchema(
            titulo="Aviso PorCohorte",
            cuerpo="Cuerpo",
            alcance="PorCohorte",
            inicio_en=_ahora(),
        )
    assert "cohorte_id" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# Task 6.3 — RED→GREEN: test_feed_excluye_fuera_de_vigencia
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_feed_excluye_fuera_de_vigencia(db_session):
    """Aviso con fin_en en el pasado no aparece en feed."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)

    # Aviso vencido (fin_en ayer)
    await _make_aviso(
        db_session, tenant.id,
        alcance="Global",
        inicio_en=_ayer() - timedelta(days=1),
        fin_en=_ayer(),
    )
    # Aviso vigente
    aviso_vigente = await _make_aviso(
        db_session, tenant.id,
        alcance="Global",
        titulo="Vigente",
        inicio_en=_hace_un_hora(),
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService
    service = AvisoService(db_session, tenant.id)
    feed = await service.get_feed(actor_id=actor.id)

    ids = [a.id for a in feed]
    assert aviso_vigente.id in ids
    # Verificar que solo hay el vigente (no el vencido)
    assert len(feed) == 1


# ---------------------------------------------------------------------------
# Task 6.4 — RED→GREEN+TRIANGULATE: filtrado por scope
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_feed_alcance_por_rol_solo_para_rol_destino(db_session):
    """Aviso PorRol=TUTOR solo aparece para usuario con rol TUTOR, no para otro."""
    tenant = await _make_tenant(db_session)
    tutor = await _make_usuario(db_session, tenant.id)
    otro = await _make_usuario(db_session, tenant.id)

    rol_tutor = await _make_rol(db_session, tenant.id, "TUTOR")
    rol_otro = await _make_rol(db_session, tenant.id, "PROFESOR")
    await _make_asignacion(db_session, tenant.id, tutor.id, rol_tutor.id)
    await _make_asignacion(db_session, tenant.id, otro.id, rol_otro.id)

    await _make_aviso(
        db_session, tenant.id,
        alcance="PorRol",
        rol_destino="TUTOR",
        titulo="Solo Tutores",
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService

    service_tutor = AvisoService(db_session, tenant.id)
    feed_tutor = await service_tutor.get_feed(actor_id=tutor.id)
    assert any(a.titulo == "Solo Tutores" for a in feed_tutor)

    service_otro = AvisoService(db_session, tenant.id)
    feed_otro = await service_otro.get_feed(actor_id=otro.id)
    assert not any(a.titulo == "Solo Tutores" for a in feed_otro)


@pytest.mark.asyncio
async def test_feed_alcance_global_para_todos(db_session):
    """Aviso Global aparece para cualquier usuario autenticado del tenant."""
    tenant = await _make_tenant(db_session)
    u1 = await _make_usuario(db_session, tenant.id)
    u2 = await _make_usuario(db_session, tenant.id)

    await _make_aviso(db_session, tenant.id, alcance="Global", titulo="Para Todos")
    await db_session.commit()

    from app.services.aviso_service import AvisoService

    feed1 = await AvisoService(db_session, tenant.id).get_feed(actor_id=u1.id)
    feed2 = await AvisoService(db_session, tenant.id).get_feed(actor_id=u2.id)

    assert any(a.titulo == "Para Todos" for a in feed1)
    assert any(a.titulo == "Para Todos" for a in feed2)


# ---------------------------------------------------------------------------
# Task 6.5 — RED→GREEN: test_feed_excluye_aviso_ya_confirmado
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_feed_excluye_aviso_ya_confirmado(db_session):
    """Aviso con requiere_ack=true ya confirmado no aparece en el feed."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)

    aviso = await _make_aviso(
        db_session, tenant.id,
        alcance="Global",
        requiere_ack=True,
        titulo="Con Ack",
    )
    # Crear ack manualmente
    from app.models.aviso import AcknowledgmentAviso
    ack = AcknowledgmentAviso(
        aviso_id=aviso.id,
        usuario_id=actor.id,
        tenant_id=tenant.id,
        confirmado_at=_ahora(),
    )
    db_session.add(ack)
    await db_session.commit()

    from app.services.aviso_service import AvisoService
    feed = await AvisoService(db_session, tenant.id).get_feed(actor_id=actor.id)

    assert not any(a.titulo == "Con Ack" for a in feed)


# ---------------------------------------------------------------------------
# Task 6.6 — RED→GREEN: test_feed_sin_ack_requerido_siempre_visible
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_feed_sin_ack_requerido_siempre_visible(db_session):
    """Aviso requiere_ack=false siempre visible aunque haya ack."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)

    aviso = await _make_aviso(
        db_session, tenant.id,
        alcance="Global",
        requiere_ack=False,
        titulo="Sin Ack",
    )
    # Crear ack (no debería afectar visibilidad)
    from app.models.aviso import AcknowledgmentAviso
    ack = AcknowledgmentAviso(
        aviso_id=aviso.id,
        usuario_id=actor.id,
        tenant_id=tenant.id,
        confirmado_at=_ahora(),
    )
    db_session.add(ack)
    await db_session.commit()

    from app.services.aviso_service import AvisoService
    feed = await AvisoService(db_session, tenant.id).get_feed(actor_id=actor.id)

    assert any(a.titulo == "Sin Ack" for a in feed)


# ---------------------------------------------------------------------------
# Task 6.7 — RED→GREEN+TRIANGULATE: test_ack_crea_registro + idempotencia
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ack_crea_registro(db_session):
    """POST ack sobre aviso con requiere_ack=True crea registro."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    aviso = await _make_aviso(
        db_session, tenant.id, alcance="Global", requiere_ack=True
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService
    from sqlalchemy import select
    from app.models.aviso import AcknowledgmentAviso

    service = AvisoService(db_session, tenant.id)
    result = await service.confirmar_ack(actor_id=actor.id, aviso_id=aviso.id)
    await db_session.commit()

    assert result.aviso_id == aviso.id
    assert result.usuario_id == actor.id
    assert result.confirmado_at is not None

    # Verificar en BD
    stmt = select(AcknowledgmentAviso).where(
        AcknowledgmentAviso.aviso_id == aviso.id,
        AcknowledgmentAviso.usuario_id == actor.id,
    )
    res = await db_session.execute(stmt)
    acks = res.scalars().all()
    assert len(acks) == 1


@pytest.mark.asyncio
async def test_ack_idempotente_no_duplica(db_session):
    """Segunda llamada a confirmar_ack retorna 200 sin nuevo registro."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    aviso = await _make_aviso(
        db_session, tenant.id, alcance="Global", requiere_ack=True
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService
    from sqlalchemy import select
    from app.models.aviso import AcknowledgmentAviso

    service = AvisoService(db_session, tenant.id)

    # Primera llamada
    r1 = await service.confirmar_ack(actor_id=actor.id, aviso_id=aviso.id)
    await db_session.commit()

    # Segunda llamada — debe ser idempotente
    r2 = await service.confirmar_ack(actor_id=actor.id, aviso_id=aviso.id)
    await db_session.commit()

    assert r1.aviso_id == r2.aviso_id

    # Solo debe existir UN registro
    stmt = select(AcknowledgmentAviso).where(
        AcknowledgmentAviso.aviso_id == aviso.id,
        AcknowledgmentAviso.usuario_id == actor.id,
    )
    res = await db_session.execute(stmt)
    acks = res.scalars().all()
    assert len(acks) == 1


# ---------------------------------------------------------------------------
# Task 6.8 — RED→GREEN: test_ack_en_aviso_sin_requiere_ack_falla_422
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ack_en_aviso_sin_requiere_ack_falla_422(db_session):
    """Intentar ack en aviso requiere_ack=False → 422."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    aviso = await _make_aviso(
        db_session, tenant.id, alcance="Global", requiere_ack=False
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService

    service = AvisoService(db_session, tenant.id)
    with pytest.raises(HTTPException) as exc_info:
        await service.confirmar_ack(actor_id=actor.id, aviso_id=aviso.id)

    assert exc_info.value.status_code == 422


# ---------------------------------------------------------------------------
# Task 6.9 — RED→GREEN: test_contadores_derivados
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_contadores_derivados(db_session):
    """total_confirmados = COUNT real de AcknowledgmentAviso; no campo desnormalizado."""
    tenant = await _make_tenant(db_session)
    actor1 = await _make_usuario(db_session, tenant.id)
    actor2 = await _make_usuario(db_session, tenant.id)
    aviso = await _make_aviso(
        db_session, tenant.id, alcance="Global", requiere_ack=True
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService

    service = AvisoService(db_session, tenant.id)

    # Sin acks
    contadores = await service.get_contadores(actor_id=actor1.id, aviso_id=aviso.id)
    assert contadores.total_confirmados == 0

    # Primer ack
    await service.confirmar_ack(actor_id=actor1.id, aviso_id=aviso.id)
    await db_session.commit()
    contadores = await service.get_contadores(actor_id=actor1.id, aviso_id=aviso.id)
    assert contadores.total_confirmados == 1

    # Segundo ack de otro usuario
    await service.confirmar_ack(actor_id=actor2.id, aviso_id=aviso.id)
    await db_session.commit()
    contadores = await service.get_contadores(actor_id=actor1.id, aviso_id=aviso.id)
    assert contadores.total_confirmados == 2


# ---------------------------------------------------------------------------
# Task 8.1 — RED→GREEN: test_audit_aviso_publicar_generado
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_audit_aviso_publicar_generado(db_session):
    """AVISO_PUBLICAR aparece en audit_log tras crear aviso."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    from app.schemas.aviso import AvisoCreateSchema
    from app.services.aviso_service import AvisoService
    from sqlalchemy import select
    from app.models.audit_log import AuditLog

    service = AvisoService(db_session, tenant.id)
    data = AvisoCreateSchema(
        titulo="Aviso Auditado",
        cuerpo="Cuerpo",
        alcance="Global",
        inicio_en=_ahora(),
    )
    result = await service.crear_aviso(actor_id=actor.id, data=data)
    await db_session.commit()

    stmt = select(AuditLog).where(
        AuditLog.actor_id == actor.id,
        AuditLog.accion == "AVISO_PUBLICAR",
    )
    res = await db_session.execute(stmt)
    logs = res.scalars().all()
    assert len(logs) == 1
    assert str(result.id) in str(logs[0].detalle)


# ---------------------------------------------------------------------------
# Task 8.2 — RED→GREEN: test_audit_aviso_ack_generado
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_audit_aviso_ack_generado(db_session):
    """AVISO_ACK aparece en audit_log tras confirmar lectura."""
    tenant = await _make_tenant(db_session)
    actor = await _make_usuario(db_session, tenant.id)
    aviso = await _make_aviso(
        db_session, tenant.id, alcance="Global", requiere_ack=True
    )
    await db_session.commit()

    from app.services.aviso_service import AvisoService
    from sqlalchemy import select
    from app.models.audit_log import AuditLog

    service = AvisoService(db_session, tenant.id)
    await service.confirmar_ack(actor_id=actor.id, aviso_id=aviso.id)
    await db_session.commit()

    stmt = select(AuditLog).where(
        AuditLog.actor_id == actor.id,
        AuditLog.accion == "AVISO_ACK",
    )
    res = await db_session.execute(stmt)
    logs = res.scalars().all()
    assert len(logs) == 1
    assert str(aviso.id) in str(logs[0].detalle)
