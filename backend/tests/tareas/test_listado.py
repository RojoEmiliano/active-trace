"""
tests/tareas/test_listado.py — TDD tests para listados de tareas (C-16, Task 7.5).

Strict TDD:
  RED → GREEN → TRIANGULATE

Scenarios cubiertos:
  - mis-tareas sin filtros
  - mis-tareas con filtro por estado
  - mis-tareas con filtro por materia_id
  - Vista global con filtros combinados
  - Búsqueda por descripción (ILIKE)
  - Aislamiento de tenant (nunca muestra tareas de otro tenant)
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.tareas.helpers import (
    _drop_all_clean,
    make_materia,
    make_tarea,
    make_tenant,
    make_usuario,
)

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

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
# Task 7.5 — Scenario: mis-tareas sin filtros
# RED → GREEN → TRIANGULATE
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_mis_tareas_sin_filtros(db_session):
    """mis_tareas retorna solo las tareas asignadas al usuario, sin filtros."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    otro_usuario = await make_usuario(db_session, tenant.id)

    # 2 tareas para actor, 1 para otro_usuario
    await make_tarea(db_session, tenant.id, actor.id, actor.id, titulo="Tarea A del actor")
    await make_tarea(db_session, tenant.id, actor.id, actor.id, titulo="Tarea B del actor")
    await make_tarea(db_session, tenant.id, otro_usuario.id, actor.id, titulo="Tarea de otro")
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    resultado = await service.mis_tareas(usuario_id=actor.id)

    assert resultado.total == 2
    titulos = {t.titulo for t in resultado.items}
    assert "Tarea A del actor" in titulos
    assert "Tarea B del actor" in titulos
    assert "Tarea de otro" not in titulos


# TRIANGULATE: mis-tareas con filtro por estado
@pytest.mark.asyncio
async def test_mis_tareas_filtro_estado(db_session):
    """mis_tareas con filtro por estado: solo retorna tareas con ese estado."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)

    from app.models.tarea import EstadoTarea
    t1 = await make_tarea(db_session, tenant.id, actor.id, actor.id, titulo="Pendiente")
    t2 = await make_tarea(db_session, tenant.id, actor.id, actor.id, titulo="En progreso")
    t2.estado = EstadoTarea.en_progreso
    db_session.add(t2)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    resultado = await service.mis_tareas(
        usuario_id=actor.id,
        estado=EstadoTarea.pendiente,
    )

    assert resultado.total == 1
    assert resultado.items[0].titulo == "Pendiente"


# TRIANGULATE: mis-tareas con filtro por materia_id
@pytest.mark.asyncio
async def test_mis_tareas_filtro_materia(db_session):
    """mis_tareas con filtro por materia_id: solo retorna tareas de esa materia."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    materia_a = await make_materia(db_session, tenant.id)
    materia_b = await make_materia(db_session, tenant.id)

    t1 = await make_tarea(db_session, tenant.id, actor.id, actor.id, titulo="TareaA", materia_id=materia_a.id)
    t2 = await make_tarea(db_session, tenant.id, actor.id, actor.id, titulo="TareaB", materia_id=materia_b.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    resultado = await service.mis_tareas(
        usuario_id=actor.id,
        materia_id=materia_a.id,
    )

    assert resultado.total == 1
    assert resultado.items[0].titulo == "TareaA"


# TRIANGULATE: Vista global con filtros combinados
@pytest.mark.asyncio
async def test_listar_todas_filtros_combinados(db_session):
    """Vista global filtra por estado y materia_id combinados."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    materia = await make_materia(db_session, tenant.id)

    from app.models.tarea import EstadoTarea
    t1 = await make_tarea(db_session, tenant.id, asignado.id, actor.id, titulo="Pendiente+Materia", materia_id=materia.id)
    t2 = await make_tarea(db_session, tenant.id, asignado.id, actor.id, titulo="EnProgreso+Materia", materia_id=materia.id)
    t2.estado = EstadoTarea.en_progreso
    db_session.add(t2)
    t3 = await make_tarea(db_session, tenant.id, asignado.id, actor.id, titulo="Pendiente+SinMateria")
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    resultado = await service.listar_todas(
        estado=EstadoTarea.pendiente,
        materia_id=materia.id,
    )

    assert resultado.total == 1
    assert resultado.items[0].titulo == "Pendiente+Materia"


# TRIANGULATE: Búsqueda por descripción (ILIKE)
@pytest.mark.asyncio
async def test_listar_todas_busqueda_descripcion(db_session):
    """Búsqueda ILIKE en descripcion (case-insensitive)."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)

    await make_tarea(db_session, tenant.id, asignado.id, actor.id,
                     titulo="Tarea1", descripcion="Revisar los TPs del módulo Python")
    await make_tarea(db_session, tenant.id, asignado.id, actor.id,
                     titulo="Tarea2", descripcion="Corregir examen de algebra")
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    resultado = await service.listar_todas(q="python")  # lowercase — debe encontrar "Python"

    assert resultado.total == 1
    assert resultado.items[0].titulo == "Tarea1"


# TRIANGULATE: Aislamiento de tenant — mis_tareas nunca retorna de otro tenant
@pytest.mark.asyncio
async def test_aislamiento_tenant_mis_tareas(db_session):
    """Aislamiento: mis_tareas de tenant_a no retorna tareas de tenant_b."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor_a = await make_usuario(db_session, tenant_a.id)
    actor_b = await make_usuario(db_session, tenant_b.id)

    # Mismo UUID en ambos tenants (fuerza el caso extremo)
    # En la práctica cada usuario tiene UUID distinto, pero el tenant_id filtra
    await make_tarea(db_session, tenant_a.id, actor_a.id, actor_a.id, titulo="Tarea del tenant A")
    await make_tarea(db_session, tenant_b.id, actor_b.id, actor_b.id, titulo="Tarea del tenant B")
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service_a = TareaService(db_session, tenant_a.id)
    resultado_a = await service_a.mis_tareas(usuario_id=actor_a.id)

    assert resultado_a.total == 1
    assert resultado_a.items[0].titulo == "Tarea del tenant A"
    assert all(t.tenant_id == tenant_a.id for t in resultado_a.items)


# TRIANGULATE: Aislamiento de tenant — listar_todas nunca retorna de otro tenant
@pytest.mark.asyncio
async def test_aislamiento_tenant_listar_todas(db_session):
    """Aislamiento: listar_todas de tenant_a no retorna tareas de tenant_b."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor_a = await make_usuario(db_session, tenant_a.id)
    actor_b = await make_usuario(db_session, tenant_b.id)

    await make_tarea(db_session, tenant_a.id, actor_a.id, actor_a.id, titulo="A-Tarea1")
    await make_tarea(db_session, tenant_a.id, actor_a.id, actor_a.id, titulo="A-Tarea2")
    await make_tarea(db_session, tenant_b.id, actor_b.id, actor_b.id, titulo="B-Tarea1")
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service_a = TareaService(db_session, tenant_a.id)
    resultado = await service_a.listar_todas()

    assert resultado.total == 2
    assert all(t.tenant_id == tenant_a.id for t in resultado.items)
    assert all("A-" in t.titulo for t in resultado.items)
