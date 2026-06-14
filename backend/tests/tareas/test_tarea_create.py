"""
tests/tareas/test_tarea_create.py — TDD tests para creación de tareas (C-16, Task 7.1).

Strict TDD:
  RED   → test escrito contra código inexistente
  GREEN → implementación mínima
  TRIANGULATE → casos adicionales

Scenarios cubiertos:
  - Alta exitosa de tarea
  - Alta sin materia (institucional)
  - Alta con asignado_a de otro tenant (espera 422)
  - Alta sin permiso tareas:gestionar (no aplica en service layer — se verifica con guard)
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
    make_tenant,
    make_tarea,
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
# Task 7.1 — Scenario: Alta exitosa de tarea
# RED: test escrito antes de implementar TareaService.crear_tarea
# GREEN: TareaService.crear_tarea crea la tarea con estado Pendiente
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_crear_tarea_exitosa(db_session):
    """Alta exitosa: la tarea se crea en estado Pendiente con asignado_por desde sesión."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    materia = await make_materia(db_session, tenant.id)
    await db_session.commit()

    from app.schemas.tarea import TareaCreate
    from app.services.tarea_service import TareaService
    from app.models.tarea import EstadoTarea

    service = TareaService(db_session, tenant.id)
    body = TareaCreate(
        titulo="Corregir entregas",
        descripcion="Revisar los TP entregados",
        asignado_a=asignado.id,
        materia_id=materia.id,
    )
    tarea = await service.crear_tarea(body, actor_id=actor.id)
    await db_session.commit()

    assert tarea.id is not None
    assert tarea.titulo == "Corregir entregas"
    assert tarea.estado == EstadoTarea.pendiente
    assert tarea.asignado_a == asignado.id
    assert tarea.asignado_por == actor.id  # desde sesión, no del body
    assert tarea.materia_id == materia.id
    assert tarea.tenant_id == tenant.id
    assert tarea.deleted_at is None


# TRIANGULATE: Alta sin materia (institucional)
@pytest.mark.asyncio
async def test_crear_tarea_sin_materia(db_session):
    """Alta institucional: materia_id null es válido."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    asignado = await make_usuario(db_session, tenant.id)
    await db_session.commit()

    from app.schemas.tarea import TareaCreate
    from app.services.tarea_service import TareaService
    from app.models.tarea import EstadoTarea

    service = TareaService(db_session, tenant.id)
    body = TareaCreate(
        titulo="Tarea institucional",
        descripcion=None,
        asignado_a=asignado.id,
    )
    tarea = await service.crear_tarea(body, actor_id=actor.id)
    await db_session.commit()

    assert tarea.estado == EstadoTarea.pendiente
    assert tarea.materia_id is None


# TRIANGULATE: Alta con asignado_a de otro tenant → 422
@pytest.mark.asyncio
async def test_crear_tarea_asignado_otro_tenant(db_session):
    """Si asignado_a pertenece a otro tenant, el servicio lanza 422."""
    tenant_a = await make_tenant(db_session)
    tenant_b = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant_a.id)
    usuario_otro_tenant = await make_usuario(db_session, tenant_b.id)
    await db_session.commit()

    from app.schemas.tarea import TareaCreate
    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant_a.id)
    body = TareaCreate(
        titulo="Tarea cross-tenant",
        asignado_a=usuario_otro_tenant.id,
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.crear_tarea(body, actor_id=actor.id)

    assert exc_info.value.status_code == 422


# TRIANGULATE: asignado_a con UUID inexistente → 422
@pytest.mark.asyncio
async def test_crear_tarea_asignado_inexistente(db_session):
    """Si asignado_a no existe, el servicio lanza 422."""
    tenant = await make_tenant(db_session)
    actor = await make_usuario(db_session, tenant.id)
    await db_session.commit()

    from app.schemas.tarea import TareaCreate
    from app.services.tarea_service import TareaService

    service = TareaService(db_session, tenant.id)
    body = TareaCreate(
        titulo="Tarea inexistente",
        asignado_a=uuid.uuid4(),  # UUID que no existe
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.crear_tarea(body, actor_id=actor.id)

    assert exc_info.value.status_code == 422
