"""
tests/tareas/test_tarea_asignacion.py — TDD tests para delegación de tareas (C-16, Task 7.2).

Strict TDD:
  RED → GREEN → TRIANGULATE

Scenarios cubiertos:
  - Delegación exitosa con trazabilidad (asignado_por inmutable)
  - Delegación a usuario de otro tenant (422)
  - Delegación de tarea Resuelta (409)
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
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
# Task 7.2 — Scenario: Delegación exitosa
# RED: test escrito antes de implementar TareaService.delegar_tarea
# GREEN: delegación actualiza asignado_a, asignado_por permanece igual
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_delegacion_exitosa(db_session):
    """Delegar a otro usuario del mismo tenant: asignado_a cambia, asignado_por no."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado_original = await make_usuario(db_session, tenant.id)
    nuevo_asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado_original.id, actor.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    tarea_actualizada = await service.delegar_tarea(
        tarea_id=tarea.id,
        nuevo_asignado_a=nuevo_asignado.id,
        actor_id=actor.id,
    )
    await db_session.commit()

    assert tarea_actualizada.asignado_a == nuevo_asignado.id
    assert tarea_actualizada.asignado_por == actor.id  # inmutable
    assert tarea_actualizada.tenant_id == tenant.id


# TRIANGULATE: Delegación a usuario de otro tenant → 422
@pytest.mark.asyncio
async def test_delegacion_usuario_otro_tenant(db_session):
    """Delegar a usuario de otro tenant: 422."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant_a.id)
    asignado = await make_usuario(db_session, tenant_a.id)
    usuario_otro_tenant = await make_usuario(db_session, tenant_b.id)
    tarea = await make_tarea(db_session, tenant_a.id, asignado.id, actor.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.delegar_tarea(
            tarea_id=tarea.id,
            nuevo_asignado_a=usuario_otro_tenant.id,
            actor_id=actor.id,
        )

    assert exc_info.value.status_code == 422


# TRIANGULATE: Delegación de tarea Resuelta → 409
@pytest.mark.asyncio
async def test_delegacion_tarea_resuelta(db_session):
    """Delegar una tarea en estado Resuelta: 409."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    nuevo_asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado.id, actor.id)

    # Llevar a estado Resuelta: Pendiente → En progreso → Resuelta
    from app.models.tarea import EstadoTarea
    tarea.estado = EstadoTarea.resuelta
    db_session.add(tarea)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.delegar_tarea(
            tarea_id=tarea.id,
            nuevo_asignado_a=nuevo_asignado.id,
            actor_id=actor.id,
        )

    assert exc_info.value.status_code == 409


# TRIANGULATE: Delegación de tarea de otro tenant → 404
@pytest.mark.asyncio
async def test_delegacion_tarea_otro_tenant(db_session):
    """Delegar tarea de otro tenant: 404 (no se expone que existe)."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor_a = await make_usuario(db_session, tenant_a.id)
    actor_b = await make_usuario(db_session, tenant_b.id)
    asignado_b = await make_usuario(db_session, tenant_b.id)
    tarea_b = await make_tarea(db_session, tenant_b.id, asignado_b.id, actor_b.id)
    await db_session.commit()

    from app.services.tarea_service import TareaService

    # service del tenant_a intenta delegar tarea del tenant_b
    service = TareaService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.delegar_tarea(
            tarea_id=tarea_b.id,
            nuevo_asignado_a=actor_a.id,
            actor_id=actor_a.id,
        )

    assert exc_info.value.status_code == 404
