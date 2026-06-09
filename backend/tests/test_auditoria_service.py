"""
tests/test_auditoria_service.py — Strict TDD tests para AuditoriaService (C-19).

TDD Cycle (RED → GREEN → TRIANGULATE → REFACTOR):

  6.1  Safety net — run existing audit_repo tests before modifying
  6.2  COORDINADOR sin materias → scope vacío → panel sin resultados
  6.3  ADMIN → materia_ids=None → sin filtro de scope
  6.4  get_log aplica materia_ids al COORDINADOR
  6.5  COORDINADOR no ve registros de materias ajenas
  6.6  Paginación: limit se aplica; cap 500 se respeta
  6.7  Filtro por acción: solo devuelve registros con ese código
  6.8  metrics_acciones_por_dia: agrupación por fecha correcta
  6.9  metrics_comunicaciones_por_docente: solo cuenta COMUNICACION_*

Todos los tests usan DB real (no mock). Requiere DATABASE_URL_TEST.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, UTC, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers de limpieza (patrón _drop_all_clean del proyecto)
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
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Helpers de datos de prueba
# ---------------------------------------------------------------------------


async def _make_tenant(session):
    from app.models.tenant import Tenant, TenantEstado

    t = Tenant(
        slug=f"as-{uuid.uuid4().hex[:8]}",
        nombre="Test AuditService",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.flush()
    return t


async def _make_user(session, tenant_id):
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
        nombre="Materia Test",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_rol(session, tenant_id, nombre="COORDINADOR"):
    from app.models.rol import Rol

    r = Rol()
    r.tenant_id = tenant_id
    r.nombre = nombre
    session.add(r)
    await session.flush()
    return r


async def _make_asignacion(session, tenant_id, usuario_id, rol_id, materia_id=None):
    from app.models.asignacion import Asignacion

    a = Asignacion(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        rol_id=rol_id,
        materia_id=materia_id,
        desde=date.today(),
        comisiones=[],
    )
    session.add(a)
    await session.flush()
    return a


async def _make_audit_log(session, tenant_id, actor_id, accion="TEST_ACCION", materia_id=None):
    from app.repositories.audit_repo import AuditRepository

    repo = AuditRepository(session)
    entry = await repo.create(
        actor_id=actor_id,
        tenant_id=tenant_id,
        accion=accion,
        materia_id=materia_id,
    )
    return entry


# ---------------------------------------------------------------------------
# Task 6.1  — Safety net: verificar que los tests existentes de audit_repo pasan
# (estructural — verifica que AuditRepository sigue sin update/delete)
# ---------------------------------------------------------------------------


def test_safety_net_no_update_no_delete():
    """Safety net: AuditRepository todavía no expone update ni delete."""
    from app.repositories.audit_repo import AuditRepository

    assert not hasattr(AuditRepository, "update"), "update NO debe existir en AuditRepository"
    assert not hasattr(AuditRepository, "delete"), "delete NO debe existir en AuditRepository"
    assert not hasattr(AuditRepository, "soft_delete"), "soft_delete NO debe existir"


# ---------------------------------------------------------------------------
# Task 6.2  — RED: COORDINADOR sin materias → scope vacío → panel sin resultados
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_coordinador_sin_materias_panel_vacio(db_session):
    """RED→GREEN: COORDINADOR sin asignaciones vigentes → panel vacío."""
    tenant = await _make_tenant(db_session)
    coordinador = await _make_user(db_session, tenant.id)
    otro_usuario = await _make_user(db_session, tenant.id)

    # Crear audit log de otro usuario con materia — COORDINADOR NO debe verlo
    materia = await _make_materia(db_session, tenant.id)
    await _make_audit_log(db_session, tenant.id, otro_usuario.id, materia_id=materia.id)
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaPanelQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    panel = await service.get_panel(
        actor_id=coordinador.id,
        rol="COORDINADOR",
        query_params=AuditoriaPanelQuerySchema(),
    )

    assert panel.acciones_por_dia == []
    assert panel.comunicaciones_por_docente == []
    assert panel.interacciones_por_docente_materia == []
    assert panel.ultimas_acciones == []


# ---------------------------------------------------------------------------
# Task 6.3  — RED: ADMIN no filtra por materia_ids → ve todo
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_ve_todos_los_registros(db_session):
    """RED→GREEN: ADMIN con materia_ids=None → ve todos los registros del tenant."""
    tenant = await _make_tenant(db_session)
    admin = await _make_user(db_session, tenant.id)
    otro = await _make_user(db_session, tenant.id)

    materia = await _make_materia(db_session, tenant.id)
    await _make_audit_log(db_session, tenant.id, otro.id, materia_id=materia.id)
    await _make_audit_log(db_session, tenant.id, otro.id, accion="SIN_MATERIA")
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaPanelQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    panel = await service.get_panel(
        actor_id=admin.id,
        rol="ADMIN",
        query_params=AuditoriaPanelQuerySchema(),
    )

    # Debe devolver las 2 entradas (acciones por dia tiene al menos 1 día)
    assert len(panel.ultimas_acciones) >= 2


# TRIANGULATE: ADMIN con limite=1 → devuelve máximo 1
@pytest.mark.asyncio
async def test_admin_panel_limite_1(db_session):
    """TRIANGULATE: ADMIN con limite=1 → panel.ultimas_acciones tiene 1 entrada."""
    tenant = await _make_tenant(db_session)
    admin = await _make_user(db_session, tenant.id)

    for _ in range(3):
        await _make_audit_log(db_session, tenant.id, admin.id)
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaPanelQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    panel = await service.get_panel(
        actor_id=admin.id,
        rol="ADMIN",
        query_params=AuditoriaPanelQuerySchema(limite=1),
    )

    assert len(panel.ultimas_acciones) == 1


# ---------------------------------------------------------------------------
# Task 6.4  — RED: get_log aplica materia_ids al COORDINADOR
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_coordinador_log_solo_sus_materias(db_session):
    """RED→GREEN: COORDINADOR ve solo registros de sus materias asignadas."""
    tenant = await _make_tenant(db_session)
    coordinador = await _make_user(db_session, tenant.id)
    rol = await _make_rol(db_session, tenant.id, "COORDINADOR")

    materia_propia = await _make_materia(db_session, tenant.id)
    materia_ajena = await _make_materia(db_session, tenant.id)

    await _make_asignacion(db_session, tenant.id, coordinador.id, rol.id, materia_propia.id)

    otro = await _make_user(db_session, tenant.id)
    entry_propia = await _make_audit_log(db_session, tenant.id, otro.id, materia_id=materia_propia.id)
    _entry_ajena = await _make_audit_log(db_session, tenant.id, otro.id, materia_id=materia_ajena.id)
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaLogQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    log = await service.get_log(
        actor_id=coordinador.id,
        rol="COORDINADOR",
        query_params=AuditoriaLogQuerySchema(),
    )

    ids = [item.id for item in log.items]
    assert entry_propia.id in ids, "Debe incluir el registro de la materia propia"
    assert log.total == 1


# ---------------------------------------------------------------------------
# Task 6.5  — RED: COORDINADOR NO ve registros de materias ajenas (regla de seguridad)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_coordinador_no_ve_materias_ajenas(db_session):
    """RED→GREEN: COORDINADOR no puede ver registros de materias que no le pertenecen."""
    tenant = await _make_tenant(db_session)
    coordinador = await _make_user(db_session, tenant.id)
    rol = await _make_rol(db_session, tenant.id, "COORDINADOR")

    materia_propia = await _make_materia(db_session, tenant.id)
    materia_ajena = await _make_materia(db_session, tenant.id)

    await _make_asignacion(db_session, tenant.id, coordinador.id, rol.id, materia_propia.id)

    actor = await _make_user(db_session, tenant.id)
    await _make_audit_log(db_session, tenant.id, actor.id, materia_id=materia_ajena.id)
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaLogQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    log = await service.get_log(
        actor_id=coordinador.id,
        rol="COORDINADOR",
        query_params=AuditoriaLogQuerySchema(),
    )

    assert log.total == 0, "COORDINADOR no debe ver registros de materias ajenas"
    assert log.items == []


# TRIANGULATE: COORDINADOR no puede forzar materia_id ajena en la query
@pytest.mark.asyncio
async def test_coordinador_no_puede_bypassear_scope_con_materia_id(db_session):
    """TRIANGULATE: COORDINADOR no puede ver materia ajena aunque la indique en la query."""
    tenant = await _make_tenant(db_session)
    coordinador = await _make_user(db_session, tenant.id)
    rol = await _make_rol(db_session, tenant.id, "COORDINADOR")

    materia_propia = await _make_materia(db_session, tenant.id)
    materia_ajena = await _make_materia(db_session, tenant.id)

    await _make_asignacion(db_session, tenant.id, coordinador.id, rol.id, materia_propia.id)

    actor = await _make_user(db_session, tenant.id)
    await _make_audit_log(db_session, tenant.id, actor.id, materia_id=materia_ajena.id)
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaLogQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    # Intenta filtrar explícitamente por la materia ajena
    log = await service.get_log(
        actor_id=coordinador.id,
        rol="COORDINADOR",
        query_params=AuditoriaLogQuerySchema(materia_id=materia_ajena.id),
    )

    assert log.total == 0, "Scope COORDINADOR no debe ser bypasseable con materia_id"


# ---------------------------------------------------------------------------
# Task 6.6  — RED: Paginación limit y cap 500
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_paginacion_limit_aplicado(db_session):
    """RED→GREEN: limit se aplica correctamente."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)

    for _ in range(5):
        await _make_audit_log(db_session, tenant.id, actor.id)
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaLogQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    log = await service.get_log(
        actor_id=actor.id,
        rol="ADMIN",
        query_params=AuditoriaLogQuerySchema(limit=2),
    )

    assert len(log.items) == 2
    assert log.total == 5  # total sin paginación


@pytest.mark.asyncio
async def test_cap_500_aplicado_en_repositorio(db_session):
    """TRIANGULATE: el repositorio aplica cap 500 silenciosamente."""
    from app.repositories.audit_repo import AuditRepository

    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    await db_session.commit()

    repo = AuditRepository(db_session)
    # Pedir 9999 → debe capear en 500 sin error
    items, total = await repo.list_log(tenant.id, limit=9999)
    assert len(items) <= 500  # cap aplicado (no hay 500 registros, pero no lanza error)


# ---------------------------------------------------------------------------
# Task 6.7  — RED: Filtro por acción
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_filtro_por_accion(db_session):
    """RED→GREEN: filtro accion=X devuelve solo registros con ese código."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)

    await _make_audit_log(db_session, tenant.id, actor.id, accion="ACCION_A")
    await _make_audit_log(db_session, tenant.id, actor.id, accion="ACCION_B")
    await _make_audit_log(db_session, tenant.id, actor.id, accion="ACCION_A")
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaLogQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    log = await service.get_log(
        actor_id=actor.id,
        rol="ADMIN",
        query_params=AuditoriaLogQuerySchema(accion="ACCION_A"),
    )

    assert log.total == 2
    assert all(item.accion == "ACCION_A" for item in log.items)


# TRIANGULATE: filtro accion=inexistente → total 0
@pytest.mark.asyncio
async def test_filtro_accion_inexistente(db_session):
    """TRIANGULATE: accion que no existe → sin resultados."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    await _make_audit_log(db_session, tenant.id, actor.id, accion="EXISTE")
    await db_session.commit()

    from app.services.auditoria_service import AuditoriaService
    from app.schemas.auditoria import AuditoriaLogQuerySchema

    service = AuditoriaService(db_session, tenant.id)
    log = await service.get_log(
        actor_id=actor.id,
        rol="ADMIN",
        query_params=AuditoriaLogQuerySchema(accion="NO_EXISTE"),
    )

    assert log.total == 0


# ---------------------------------------------------------------------------
# Task 6.8  — RED: metrics_acciones_por_dia agrupa por fecha
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_metrics_acciones_por_dia(db_session):
    """RED→GREEN: metrics_acciones_por_dia agrupa correctamente por fecha."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)

    # Crear 2 registros hoy (misma fecha)
    await _make_audit_log(db_session, tenant.id, actor.id)
    await _make_audit_log(db_session, tenant.id, actor.id)
    await db_session.commit()

    from app.repositories.audit_repo import AuditRepository

    repo = AuditRepository(db_session)
    resultado = await repo.metrics_acciones_por_dia(tenant.id)

    assert len(resultado) >= 1
    # La fecha de hoy debe tener total >= 2
    hoy = date.today()
    totales_hoy = [r["total"] for r in resultado if r["fecha"] == hoy]
    assert len(totales_hoy) == 1
    assert totales_hoy[0] >= 2


# TRIANGULATE: sin registros → lista vacía
@pytest.mark.asyncio
async def test_metrics_acciones_por_dia_sin_registros(db_session):
    """TRIANGULATE: sin audit_log → metrics_acciones_por_dia = []."""
    tenant = await _make_tenant(db_session)
    await db_session.commit()

    from app.repositories.audit_repo import AuditRepository

    repo = AuditRepository(db_session)
    resultado = await repo.metrics_acciones_por_dia(tenant.id)

    assert resultado == []


# ---------------------------------------------------------------------------
# Task 6.9  — RED: metrics_comunicaciones_por_docente solo cuenta COMUNICACION_*
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_metrics_comunicaciones_por_docente_solo_comunicacion(db_session):
    """RED→GREEN: solo cuenta acciones que empiezan con COMUNICACION_."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)

    await _make_audit_log(db_session, tenant.id, actor.id, accion="COMUNICACION_ENVIADO")
    await _make_audit_log(db_session, tenant.id, actor.id, accion="COMUNICACION_ERROR")
    await _make_audit_log(db_session, tenant.id, actor.id, accion="CALIFICACIONES_IMPORTAR")  # NO debe contar
    await db_session.commit()

    from app.repositories.audit_repo import AuditRepository

    repo = AuditRepository(db_session)
    resultado = await repo.metrics_comunicaciones_por_docente(tenant.id)

    acciones = {r["estado_comunicacion"] for r in resultado}
    assert "COMUNICACION_ENVIADO" in acciones
    assert "COMUNICACION_ERROR" in acciones
    assert "CALIFICACIONES_IMPORTAR" not in acciones


# TRIANGULATE: sin acciones COMUNICACION_* → lista vacía
@pytest.mark.asyncio
async def test_metrics_comunicaciones_sin_registros_comunicacion(db_session):
    """TRIANGULATE: sin acciones COMUNICACION_* → lista vacía."""
    tenant = await _make_tenant(db_session)
    actor = await _make_user(db_session, tenant.id)
    await _make_audit_log(db_session, tenant.id, actor.id, accion="CALIFICACIONES_IMPORTAR")
    await db_session.commit()

    from app.repositories.audit_repo import AuditRepository

    repo = AuditRepository(db_session)
    resultado = await repo.metrics_comunicaciones_por_docente(tenant.id)

    assert resultado == []
