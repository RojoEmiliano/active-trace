"""
tests/guardias/test_service.py — TDD tests para GuardiaService (C-13).

Strict TDD:
  Task 9.1:
  - test_registrar_guardia_asocia_asignacion_id_correcto
  - test_listado_scope_tutor_vs_coordinador
  - test_exportar_csv_contiene_encabezados_y_datos
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, UTC

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# ENUM isolation helpers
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
    t = Tenant(slug=f"gs-{uuid.uuid4().hex[:8]}", nombre="Test GS", estado=TenantEstado.activo)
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
        nombre="Programacion",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id, codigo=f"C{uuid.uuid4().hex[:4]}",
        nombre="Carrera", estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_asignacion(session, tenant_id, usuario_id):
    from app.models.asignacion import Asignacion
    from app.models.rol import Rol
    rol = Rol(tenant_id=tenant_id, nombre=f"R{uuid.uuid4().hex[:4]}")
    session.add(rol)
    await session.flush()
    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol.id,
        desde=date.today(),
    )
    session.add(a)
    await session.flush()
    return a


async def _make_full_context(session):
    tenant = await _make_tenant(session)
    usuario = await _make_usuario(session, tenant.id)
    materia = await _make_materia(session, tenant.id)
    asignacion = await _make_asignacion(session, tenant.id, usuario.id)
    await session.commit()
    return tenant, usuario, materia, asignacion


# ---------------------------------------------------------------------------
# Task 9.1 — Registrar guardia asocia asignacion_id correcto
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_registrar_guardia_asocia_asignacion_id_correcto(db_session):
    """RED → GREEN — guardia creada con el asignacion_id del TUTOR."""
    tenant, usuario, materia, asignacion = await _make_full_context(db_session)

    from app.schemas.guardia import GuardiaCreate
    from app.services.guardia_service import GuardiaService

    data = GuardiaCreate(
        materia_id=materia.id,
        fecha_hora=datetime(2026, 4, 10, 14, 0, tzinfo=UTC),
        duracion_minutos=60,
    )
    service = GuardiaService(db_session, tenant.id)
    guardia = await service.registrar_guardia(data, asignacion.id, actor_id=usuario.id)
    await db_session.commit()

    assert guardia.asignacion_id == asignacion.id
    assert guardia.tenant_id == tenant.id
    assert guardia.materia_id == materia.id


@pytest.mark.asyncio
async def test_registrar_guardia_otro_asignacion_id_no_cruza(db_session):
    """Triangulación — el asignacion_id viene del parámetro, no del body."""
    tenant, usuario, materia, asignacion = await _make_full_context(db_session)
    # Crear otro usuario y asignación
    usuario2 = await _make_usuario(db_session, tenant.id)
    asignacion2 = await _make_asignacion(db_session, tenant.id, usuario2.id)
    await db_session.commit()

    from app.schemas.guardia import GuardiaCreate
    from app.services.guardia_service import GuardiaService

    data = GuardiaCreate(
        materia_id=materia.id,
        fecha_hora=datetime(2026, 4, 10, 14, 0, tzinfo=UTC),
        duracion_minutos=60,
    )
    service = GuardiaService(db_session, tenant.id)
    # Usar asignacion2 explícitamente
    guardia2 = await service.registrar_guardia(data, asignacion2.id, actor_id=usuario2.id)
    await db_session.commit()

    assert guardia2.asignacion_id == asignacion2.id
    assert guardia2.asignacion_id != asignacion.id


# ---------------------------------------------------------------------------
# Task 9.1 — Listado con scope TUTOR vs COORDINADOR
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_listado_scope_tutor_ve_solo_sus_guardias(db_session):
    """RED → GREEN — TUTOR con scope solo ve sus propias guardias."""
    tenant, usuario1, materia, asignacion1 = await _make_full_context(db_session)
    usuario2 = await _make_usuario(db_session, tenant.id)
    asignacion2 = await _make_asignacion(db_session, tenant.id, usuario2.id)
    await db_session.commit()

    from app.schemas.guardia import GuardiaCreate, GuardiaListParams
    from app.services.guardia_service import GuardiaService

    service = GuardiaService(db_session, tenant.id)

    # TUTOR 1 registra guardia
    await service.registrar_guardia(
        GuardiaCreate(materia_id=materia.id, fecha_hora=datetime(2026, 4, 10, 14, 0, tzinfo=UTC), duracion_minutos=60),
        asignacion1.id, actor_id=usuario1.id,
    )
    # TUTOR 2 registra guardia
    await service.registrar_guardia(
        GuardiaCreate(materia_id=materia.id, fecha_hora=datetime(2026, 4, 11, 14, 0, tzinfo=UTC), duracion_minutos=60),
        asignacion2.id, actor_id=usuario2.id,
    )
    await db_session.commit()

    params = GuardiaListParams()
    # TUTOR 1 solo ve las suyas
    guardias_t1 = await service.listar_guardias(params, scope_asignacion_id=asignacion1.id)
    assert len(guardias_t1) == 1
    assert guardias_t1[0].asignacion_id == asignacion1.id


@pytest.mark.asyncio
async def test_listado_coordinador_ve_todo_el_tenant(db_session):
    """Triangulación — COORDINADOR sin scope ve todas las guardias del tenant."""
    tenant, usuario1, materia, asignacion1 = await _make_full_context(db_session)
    usuario2 = await _make_usuario(db_session, tenant.id)
    asignacion2 = await _make_asignacion(db_session, tenant.id, usuario2.id)
    await db_session.commit()

    from app.schemas.guardia import GuardiaCreate, GuardiaListParams
    from app.services.guardia_service import GuardiaService

    service = GuardiaService(db_session, tenant.id)

    await service.registrar_guardia(
        GuardiaCreate(materia_id=materia.id, fecha_hora=datetime(2026, 4, 10, 14, 0, tzinfo=UTC), duracion_minutos=60),
        asignacion1.id, actor_id=usuario1.id,
    )
    await service.registrar_guardia(
        GuardiaCreate(materia_id=materia.id, fecha_hora=datetime(2026, 4, 11, 14, 0, tzinfo=UTC), duracion_minutos=60),
        asignacion2.id, actor_id=usuario2.id,
    )
    await db_session.commit()

    params = GuardiaListParams()
    # COORDINADOR ve todo (sin scope)
    guardias_coord = await service.listar_guardias(params, scope_asignacion_id=None)
    assert len(guardias_coord) == 2


# ---------------------------------------------------------------------------
# Task 9.1 — Exportar CSV contiene encabezados y datos correctos
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_exportar_csv_contiene_encabezados(db_session):
    """RED → GREEN — el CSV tiene fila de encabezados."""
    tenant, usuario, materia, asignacion = await _make_full_context(db_session)

    from app.schemas.guardia import GuardiaCreate, GuardiaListParams
    from app.services.guardia_service import GuardiaService

    service = GuardiaService(db_session, tenant.id)
    csv_content = await service.exportar_csv(GuardiaListParams())

    assert "asignacion_id" in csv_content
    assert "materia_id" in csv_content
    assert "fecha_hora" in csv_content


@pytest.mark.asyncio
async def test_exportar_csv_contiene_datos(db_session):
    """Triangulación — el CSV tiene datos de las guardias."""
    tenant, usuario, materia, asignacion = await _make_full_context(db_session)

    from app.schemas.guardia import GuardiaCreate, GuardiaListParams
    from app.services.guardia_service import GuardiaService

    service = GuardiaService(db_session, tenant.id)
    await service.registrar_guardia(
        GuardiaCreate(
            materia_id=materia.id,
            fecha_hora=datetime(2026, 4, 10, 14, 0, tzinfo=UTC),
            duracion_minutos=60,
            notas="Nota de prueba",
        ),
        asignacion.id, actor_id=usuario.id,
    )
    await db_session.commit()

    csv_content = await service.exportar_csv(GuardiaListParams())
    lines = csv_content.strip().split("\n")
    # Encabezados + 1 fila de datos
    assert len(lines) == 2
    assert str(asignacion.id) in csv_content
    assert "Nota de prueba" in csv_content


@pytest.mark.asyncio
async def test_exportar_csv_sin_guardias_solo_encabezados(db_session):
    """Triangulación — sin guardias el CSV tiene solo encabezados."""
    tenant, usuario, materia, asignacion = await _make_full_context(db_session)

    from app.schemas.guardia import GuardiaListParams
    from app.services.guardia_service import GuardiaService

    service = GuardiaService(db_session, tenant.id)
    csv_content = await service.exportar_csv(GuardiaListParams())

    lines = [l for l in csv_content.strip().split("\n") if l]
    assert len(lines) == 1  # solo encabezados
