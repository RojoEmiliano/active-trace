"""
tests/tareas/test_tarea_estado.py — TDD tests para la máquina de estados (C-16, Task 7.3).

Strict TDD:
  RED → GREEN → TRIANGULATE

Scenarios cubiertos:
  - Todas las transiciones válidas
  - Transición inválida (422 vía InvalidTransitionError)
  - Intento en tarea de otro tenant (404)
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.tareas.helpers import (
    _drop_all_clean,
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
# Task 7.3 — Máquina de estados (unit tests — no DB)
# RED: test escrito antes de que exista TRANSICIONES_VALIDAS
# GREEN: constante TRANSICIONES_VALIDAS en service.py
# ---------------------------------------------------------------------------

def test_transicion_pendiente_a_en_progreso_valida():
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert EstadoTarea.en_progreso in TRANSICIONES_VALIDAS[EstadoTarea.pendiente]


def test_transicion_pendiente_a_cancelada_valida():
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert EstadoTarea.cancelada in TRANSICIONES_VALIDAS[EstadoTarea.pendiente]


def test_transicion_en_progreso_a_resuelta_valida():
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert EstadoTarea.resuelta in TRANSICIONES_VALIDAS[EstadoTarea.en_progreso]


def test_transicion_en_progreso_a_cancelada_valida():
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert EstadoTarea.cancelada in TRANSICIONES_VALIDAS[EstadoTarea.en_progreso]


def test_transicion_en_progreso_a_pendiente_valida():
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert EstadoTarea.pendiente in TRANSICIONES_VALIDAS[EstadoTarea.en_progreso]


def test_transicion_pendiente_a_resuelta_invalida():
    """Transición directa Pendiente → Resuelta no está permitida."""
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert EstadoTarea.resuelta not in TRANSICIONES_VALIDAS[EstadoTarea.pendiente]


def test_transicion_resuelta_a_cualquier_estado_invalida():
    """Estado Resuelta es terminal — no hay transiciones salientes."""
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert TRANSICIONES_VALIDAS[EstadoTarea.resuelta] == set()


def test_transicion_cancelada_a_cualquier_estado_invalida():
    """Estado Cancelada es terminal — no hay transiciones salientes."""
    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TRANSICIONES_VALIDAS
    assert TRANSICIONES_VALIDAS[EstadoTarea.cancelada] == set()


# ---------------------------------------------------------------------------
# Integración: cambio de estado con DB
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cambio_estado_pendiente_a_en_progreso(db_session):
    """Transición Pendiente → En progreso: persiste y retorna la tarea actualizada."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado.id, actor.id)
    await db_session.commit()

    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    tarea_actualizada = await service.cambiar_estado(
        tarea_id=tarea.id,
        nuevo_estado=EstadoTarea.en_progreso,
        actor_id=actor.id,
    )
    await db_session.commit()

    assert tarea_actualizada.estado == EstadoTarea.en_progreso


@pytest.mark.asyncio
async def test_cambio_estado_en_progreso_a_resuelta(db_session):
    """Transición En progreso → Resuelta: válida."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado.id, actor.id)
    from app.models.tarea import EstadoTarea
    tarea.estado = EstadoTarea.en_progreso
    db_session.add(tarea)
    await db_session.commit()

    from app.services.tarea_service import TareaService
    service = TareaService(db_session, tenant.id)
    tarea_actualizada = await service.cambiar_estado(
        tarea_id=tarea.id,
        nuevo_estado=EstadoTarea.resuelta,
        actor_id=actor.id,
    )
    await db_session.commit()

    assert tarea_actualizada.estado == EstadoTarea.resuelta


@pytest.mark.asyncio
async def test_transicion_invalida_lanza_error(db_session):
    """Pendiente → Resuelta directamente: InvalidTransitionError."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    tarea = await make_tarea(db_session, tenant.id, asignado.id, actor.id)
    await db_session.commit()

    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TareaService, InvalidTransitionError  # noqa: F811

    service = TareaService(db_session, tenant.id)

    with pytest.raises(InvalidTransitionError):
        await service.cambiar_estado(
            tarea_id=tarea.id,
            nuevo_estado=EstadoTarea.resuelta,
            actor_id=actor.id,
        )


@pytest.mark.asyncio
async def test_cambio_estado_tarea_otro_tenant_retorna_404(db_session):
    """Cambio de estado en tarea de otro tenant: 404."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor_a = await make_usuario(db_session, tenant_a.id)
    actor_b = await make_usuario(db_session, tenant_b.id)
    asignado_b = await make_usuario(db_session, tenant_b.id)
    tarea_b = await make_tarea(db_session, tenant_b.id, asignado_b.id, actor_b.id)
    await db_session.commit()

    from app.models.tarea import EstadoTarea
    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant_a.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.cambiar_estado(
            tarea_id=tarea_b.id,
            nuevo_estado=EstadoTarea.en_progreso,
            actor_id=actor_a.id,
        )

    assert exc_info.value.status_code == 404
