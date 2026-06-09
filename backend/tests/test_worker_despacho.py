"""
tests/test_worker_despacho.py — TDD tests para ComunicacionesWorker (C-12).

Strict TDD:
  Task 9.1 — worker procesa Enviando → Enviado exitoso (mock IEmailSender)
  Task 9.2 — fallo incrementa intentos; 3 fallos → Fallido
  Task 9.3 — recovery de mensaje bloqueado (Enviando con updated_at viejo)
  Task 9.4 — audit generado en despacho exitoso
  Task 9.5 — skip_locked: dos coroutines no procesan el mismo mensaje
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# ENUM cleanup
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

async def _setup_base(session):
    from datetime import datetime, UTC
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.entrada_padron import EntradaPadron
    from app.models.materia import Materia, MateriaEstado
    from app.models.tenant import Tenant, TenantEstado
    from app.models.usuario import Usuario
    from app.models.version_padron import VersionPadron

    tenant = Tenant(slug=f"wk-{uuid.uuid4().hex[:6]}", nombre="Worker T", estado=TenantEstado.activo)
    session.add(tenant)
    await session.flush()

    materia = Materia(
        tenant_id=tenant.id, codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre="Mat", estado=MateriaEstado.activa,
    )
    session.add(materia)
    await session.flush()

    carrera = Carrera(
        tenant_id=tenant.id, codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera", estado=CarreraEstado.activa,
    )
    session.add(carrera)
    await session.flush()

    cohorte = Cohorte(
        tenant_id=tenant.id, carrera_id=carrera.id,
        nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025,
        vig_desde=datetime.now(UTC).date(), estado=CohorteEstado.activa,
    )
    session.add(cohorte)
    await session.flush()

    email = f"p-{uuid.uuid4().hex[:8]}@t.com"
    prof = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant.id,
    )
    session.add(prof)
    await session.flush()

    vp = VersionPadron(
        tenant_id=tenant.id,
        materia_id=materia.id,
        cohorte_id=cohorte.id,
        cargado_por=prof.id,
        cargado_at=datetime.now(UTC),
        activa=True,
    )
    session.add(vp)
    await session.flush()

    alu_email = f"a-{uuid.uuid4().hex[:8]}@t.com"
    entrada = EntradaPadron(
        tenant_id=tenant.id, version_id=vp.id,
        nombre="Al", apellidos="Um",
        email=alu_email, email_lookup_hash=compute_email_lookup_hash(alu_email),
        comision="A",
    )
    session.add(entrada)
    await session.commit()

    return tenant, materia, prof, entrada


async def _create_comunicacion_in_state(session, tenant_id, materia_id, prof_id, estado, intentos=0):
    from app.models.comunicacion import Comunicacion, ComunicacionEstado
    c = Comunicacion(
        tenant_id=tenant_id,
        enviado_por_id=prof_id,
        materia_id=materia_id,
        destinatario=f"dest-{uuid.uuid4().hex[:6]}@test.com",
        asunto="Test asunto",
        cuerpo="Test cuerpo",
        estado=estado,
        lote_id=uuid.uuid4(),
        intentos=intentos,
    )
    session.add(c)
    await session.commit()
    return c


# ---------------------------------------------------------------------------
# Task 9.1 — worker procesa Enviando → Enviado exitoso
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_worker_procesa_enviando_exitoso(db_session):
    tenant, materia, prof, _ = await _setup_base(db_session)
    from app.models.comunicacion import ComunicacionEstado
    c = await _create_comunicacion_in_state(
        db_session, tenant.id, materia.id, prof.id, ComunicacionEstado.enviando
    )

    mock_sender = AsyncMock()
    mock_sender.send = AsyncMock(return_value=None)

    from workers.comunicaciones_worker import ComunicacionesWorker
    worker = ComunicacionesWorker(mock_sender)

    async with db_session.begin_nested():
        await worker._procesar_enviando(db_session)

    await db_session.commit()
    await db_session.refresh(c)

    assert c.estado == ComunicacionEstado.enviado
    assert c.enviado_at is not None
    mock_sender.send.assert_called_once()


# ---------------------------------------------------------------------------
# Task 9.2 — fallo incrementa intentos; 3 fallos → Fallido
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_worker_fallo_incrementa_intentos(db_session):
    tenant, materia, prof, _ = await _setup_base(db_session)
    from app.models.comunicacion import ComunicacionEstado
    c = await _create_comunicacion_in_state(
        db_session, tenant.id, materia.id, prof.id, ComunicacionEstado.enviando, intentos=0
    )

    mock_sender = AsyncMock()
    mock_sender.send = AsyncMock(side_effect=Exception("SMTP error"))

    from workers.comunicaciones_worker import ComunicacionesWorker
    worker = ComunicacionesWorker(mock_sender)

    await worker._procesar_enviando(db_session)
    await db_session.commit()
    await db_session.refresh(c)

    # Primer fallo: sigue en Enviando, intentos = 1
    assert c.estado == ComunicacionEstado.enviando
    assert c.intentos == 1


@pytest.mark.asyncio
async def test_worker_3_fallos_marca_fallido(db_session):
    tenant, materia, prof, _ = await _setup_base(db_session)
    from app.models.comunicacion import ComunicacionEstado
    # Crear con intentos = 2 (el tercer intento lo marca Fallido)
    c = await _create_comunicacion_in_state(
        db_session, tenant.id, materia.id, prof.id, ComunicacionEstado.enviando, intentos=2
    )

    mock_sender = AsyncMock()
    mock_sender.send = AsyncMock(side_effect=Exception("SMTP error"))

    from workers.comunicaciones_worker import ComunicacionesWorker
    worker = ComunicacionesWorker(mock_sender)

    await worker._procesar_enviando(db_session)
    await db_session.commit()
    await db_session.refresh(c)

    assert c.estado == ComunicacionEstado.fallido


# ---------------------------------------------------------------------------
# Task 9.3 — recovery de mensaje bloqueado
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_worker_recovery_mensaje_bloqueado(db_session):
    tenant, materia, prof, _ = await _setup_base(db_session)
    from app.models.comunicacion import ComunicacionEstado
    c = await _create_comunicacion_in_state(
        db_session, tenant.id, materia.id, prof.id, ComunicacionEstado.enviando, intentos=1
    )

    # Simular que updated_at es muy viejo (más de 10 minutos)
    from sqlalchemy import update
    from app.models.comunicacion import Comunicacion
    old_ts = datetime.now(UTC) - timedelta(minutes=15)
    await db_session.execute(
        update(Comunicacion).where(Comunicacion.id == c.id).values(updated_at=old_ts)
    )
    await db_session.commit()

    mock_sender = AsyncMock()
    from workers.comunicaciones_worker import ComunicacionesWorker
    worker = ComunicacionesWorker(mock_sender)

    await worker._recovery(db_session)
    await db_session.commit()
    await db_session.refresh(c)

    # Con intentos < MAX_RETRIES y updated_at viejo → reset a Pendiente
    assert c.estado == ComunicacionEstado.pendiente


# ---------------------------------------------------------------------------
# Task 9.4 — audit generado en despacho exitoso
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_worker_audit_generado_en_envio_exitoso(db_session):
    tenant, materia, prof, _ = await _setup_base(db_session)
    from app.models.comunicacion import ComunicacionEstado
    c = await _create_comunicacion_in_state(
        db_session, tenant.id, materia.id, prof.id, ComunicacionEstado.enviando
    )

    mock_sender = AsyncMock()
    mock_sender.send = AsyncMock(return_value=None)

    from workers.comunicaciones_worker import ComunicacionesWorker
    worker = ComunicacionesWorker(mock_sender)

    await worker._procesar_enviando(db_session)
    await db_session.commit()

    from sqlalchemy import select
    from app.models.audit_log import AuditLog
    result = await db_session.execute(
        select(AuditLog).where(
            AuditLog.tenant_id == tenant.id,
            AuditLog.accion == "COMUNICACION_ENVIAR",
        )
    )
    logs = list(result.scalars().all())
    assert len(logs) == 1
    assert str(c.id) in logs[0].detalle.get("comunicacion_id", "")


# ---------------------------------------------------------------------------
# Task 9.5 — skip_locked: dos coroutines no procesan el mismo mensaje
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_worker_skip_locked_no_duplica(test_engine):
    factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
        autoflush=False, autocommit=False,
    )

    # Setup en sesión independiente
    async with factory() as setup_session:
        tenant, materia, prof, _ = await _setup_base(setup_session)
        from app.models.comunicacion import ComunicacionEstado
        c = await _create_comunicacion_in_state(
            setup_session, tenant.id, materia.id, prof.id, ComunicacionEstado.enviando
        )

    processed = []
    call_count = 0

    async def slow_send(destinatario, asunto, cuerpo):
        nonlocal call_count
        call_count += 1
        processed.append(destinatario)
        await asyncio.sleep(0.1)

    mock_sender = AsyncMock()
    mock_sender.send = slow_send

    from workers.comunicaciones_worker import ComunicacionesWorker
    worker = ComunicacionesWorker(mock_sender)

    # Dos sesiones concurrentes intentan procesar el mismo mensaje
    async with factory() as s1, factory() as s2:
        async with s1.begin():
            async with s2.begin():
                await asyncio.gather(
                    worker._procesar_enviando(s1),
                    worker._procesar_enviando(s2),
                )

    # Solo una sesión debe haber tomado el mensaje (SKIP LOCKED)
    assert call_count <= 1
