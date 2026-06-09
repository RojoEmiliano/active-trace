"""
tests/test_fecha_academica.py — TDD tests para FechaAcademica (C-17).

Strict TDD:
  Task 7.1 — tests de repositorio: crear, listar con filtros, actualizar, soft delete,
             detección de duplicado
  Task 7.2 — tests de servicio: generación de fragmento LMS
             (con fechas, sin fechas, orden correcto por fecha)
  Task 7.3 — tests de endpoint (integración): CRUD completo, 409 en duplicado,
             GET fragmento-lms retorna markdown válido
  Task 7.4 — test de aislamiento de tenant
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixture de tablas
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

async def _make_tenant(session, prefix="fa"):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(
        slug=f"{prefix}-{uuid.uuid4().hex[:8]}",
        nombre="FA Tenant",
        estado=TenantEstado.activo,
    )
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
        nombre="Materia FA",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.flush()
    return m


async def _make_carrera(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    c = Carrera(
        tenant_id=tenant_id,
        codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera FA",
        estado=CarreraEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_cohorte(session, tenant_id, carrera_id):
    from app.models.cohorte import Cohorte, CohorteEstado
    c = Cohorte(
        tenant_id=tenant_id,
        carrera_id=carrera_id,
        nombre=f"K{uuid.uuid4().hex[:4]}",
        anio=2026,
        vig_desde=date.today(),
        estado=CohorteEstado.activa,
    )
    session.add(c)
    await session.flush()
    return c


async def _make_fecha(
    session, tenant_id, materia_id, cohorte_id,
    tipo_str="Parcial", numero=1, fecha_val=None, titulo="1er Parcial", periodo="2026-1",
):
    from app.models.fecha_academica import FechaAcademica, TipoFechaAcademica
    if fecha_val is None:
        fecha_val = date(2026, 7, 15)
    tipo_map = {
        "Parcial": TipoFechaAcademica.parcial,
        "TP": TipoFechaAcademica.tp,
        "Coloquio": TipoFechaAcademica.coloquio,
        "Recuperatorio": TipoFechaAcademica.recuperatorio,
    }
    f = FechaAcademica(
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        tipo=tipo_map[tipo_str],
        numero=numero,
        fecha=fecha_val,
        titulo=titulo,
        periodo=periodo,
    )
    f.tenant_id = tenant_id
    session.add(f)
    await session.flush()
    return f


def _make_app(test_engine) -> FastAPI:
    from app.core.database import get_db
    from app.main import create_app

    application = create_app()

    async def override_db():
        factory = async_sessionmaker(
            bind=test_engine, class_=AsyncSession,
            expire_on_commit=False, autoflush=False, autocommit=False,
        )
        async with factory() as session:
            yield session

    application.dependency_overrides[get_db] = override_db
    return application


def _token(user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    from app.core.security import create_access_token
    return create_access_token(str(user_id), str(tenant_id), roles=[])


async def _grant_permission(session, tenant_id, user_id, permission_name):
    from sqlalchemy import select
    from app.models.permiso import Permiso
    from app.repositories.rol_repo import RolRepository

    stmt = select(Permiso).where(Permiso.nombre == permission_name)
    result = await session.execute(stmt)
    permiso = result.scalar_one_or_none()
    if permiso is None:
        permiso = Permiso()
        permiso.nombre = permission_name
        session.add(permiso)
        await session.flush()

    repo = RolRepository(session, tenant_id)
    rol_name = f"ROL_{permission_name.replace(':', '_').upper()}_{uuid.uuid4().hex[:4]}"
    rol = await repo.create(rol_name)
    await session.flush()
    await repo.add_permiso(rol.id, permiso.id)
    await repo.asignar_rol(user_id, rol.id)
    await session.commit()


# ---------------------------------------------------------------------------
# Task 7.1 — RED → GREEN: tests de repositorio
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_repo_crear_fecha(db_session):
    """Task 7.1 — crear: repositorio persiste FechaAcademica con tenant correcto."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await db_session.commit()

    from app.models.fecha_academica import FechaAcademica, TipoFechaAcademica
    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    nueva = FechaAcademica(
        materia_id=materia.id,
        cohorte_id=cohorte.id,
        tipo=TipoFechaAcademica.parcial,
        numero=1,
        fecha=date(2026, 7, 20),
        titulo="1er Parcial",
        periodo="2026-1",
    )
    await repo.add(nueva)
    await db_session.commit()

    assert nueva.id is not None
    assert nueva.tenant_id == tenant.id


@pytest.mark.asyncio
async def test_repo_listar_con_filtros(db_session):
    """Task 7.1 — listar con filtros: retorna solo las fechas que coinciden."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="Parcial", numero=1, fecha_val=date(2026, 7, 15))
    await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="Parcial", numero=2, fecha_val=date(2026, 8, 20))
    await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="TP", numero=1, fecha_val=date(2026, 6, 10))
    await db_session.commit()

    from app.models.fecha_academica import TipoFechaAcademica
    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    parciales = await repo.listar(materia_id=materia.id, cohorte_id=cohorte.id, tipo=TipoFechaAcademica.parcial)

    assert len(parciales) == 2
    # Ordenados por fecha ascendente
    assert parciales[0].fecha < parciales[1].fecha


@pytest.mark.asyncio
async def test_repo_listar_vacio_sin_resultados(db_session):
    """Task 7.1 — triangulación: lista vacía si no hay fechas activas."""
    tenant = await _make_tenant(db_session)
    await db_session.commit()

    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    resultado = await repo.listar()

    assert resultado == []


@pytest.mark.asyncio
async def test_repo_actualizar_fecha(db_session):
    """Task 7.1 — actualizar: aplica cambios parciales correctamente."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    fecha_obj = await _make_fecha(db_session, tenant.id, materia.id, cohorte.id)
    await db_session.commit()

    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    nueva_fecha = date(2026, 9, 1)
    await repo.actualizar(fecha_obj, {"fecha": nueva_fecha, "titulo": "1er Parcial (modificado)"})
    await db_session.commit()

    await db_session.refresh(fecha_obj)
    assert fecha_obj.fecha == nueva_fecha
    assert fecha_obj.titulo == "1er Parcial (modificado)"


@pytest.mark.asyncio
async def test_repo_soft_delete_fecha(db_session):
    """Task 7.1 — soft delete: deleted_at se establece; ya no aparece en listar."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    fecha_obj = await _make_fecha(db_session, tenant.id, materia.id, cohorte.id)
    await db_session.commit()

    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    eliminado = await repo.soft_delete(fecha_obj.id)
    await db_session.commit()

    assert eliminado is True
    lista = await repo.listar()
    assert all(f.id != fecha_obj.id for f in lista)


@pytest.mark.asyncio
async def test_repo_deteccion_duplicado(db_session):
    """Task 7.1 — detección de duplicado: get_duplicado retorna registro existente."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    fecha_obj = await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="Parcial", numero=1)
    await db_session.commit()

    from app.models.fecha_academica import TipoFechaAcademica
    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    dup = await repo.get_duplicado(materia.id, cohorte.id, TipoFechaAcademica.parcial, 1)

    assert dup is not None
    assert dup.id == fecha_obj.id


@pytest.mark.asyncio
async def test_repo_no_duplicado_si_soft_deleted(db_session):
    """Task 7.1 — triangulación: get_duplicado ignora registros soft-deleted."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    fecha_obj = await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="Parcial", numero=1)
    await db_session.commit()

    from app.models.fecha_academica import TipoFechaAcademica
    from app.repositories.fecha_academica_repository import FechaAcademicaRepository

    repo = FechaAcademicaRepository(db_session, tenant.id)
    await repo.soft_delete(fecha_obj.id)
    await db_session.commit()

    dup = await repo.get_duplicado(materia.id, cohorte.id, TipoFechaAcademica.parcial, 1)
    assert dup is None


# ---------------------------------------------------------------------------
# Task 7.2 — RED → GREEN: tests de servicio (fragmento LMS)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_servicio_fragmento_lms_sin_fechas(db_session):
    """Task 7.2 — fragmento vacío si no hay fechas activas."""
    tenant = await _make_tenant(db_session)
    await db_session.commit()

    from app.services.fecha_academica_service import FechaAcademicaService

    service = FechaAcademicaService(db_session, tenant.id)
    fragmento = await service.generar_fragmento_lms(uuid.uuid4(), uuid.uuid4())

    assert fragmento == ""


@pytest.mark.asyncio
async def test_servicio_fragmento_lms_con_fechas(db_session):
    """Task 7.2 — fragmento contiene tabla markdown con las fechas."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await _make_fecha(
        db_session, tenant.id, materia.id, cohorte.id,
        tipo_str="Parcial", numero=1, fecha_val=date(2026, 7, 15), titulo="1er Parcial",
    )
    await db_session.commit()

    from app.services.fecha_academica_service import FechaAcademicaService

    service = FechaAcademicaService(db_session, tenant.id)
    fragmento = await service.generar_fragmento_lms(materia.id, cohorte.id)

    assert fragmento != ""
    assert "Parcial" in fragmento
    assert "1er Parcial" in fragmento
    assert "15/07/2026" in fragmento
    # Es una tabla markdown
    assert "|" in fragmento


@pytest.mark.asyncio
async def test_servicio_fragmento_lms_orden_ascendente(db_session):
    """Task 7.2 — triangulación: las fechas en el fragmento están ordenadas
    ascendentemente por fecha."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    # Crear en orden inverso para verificar que el servicio ordena
    await _make_fecha(
        db_session, tenant.id, materia.id, cohorte.id,
        tipo_str="Parcial", numero=2, fecha_val=date(2026, 9, 10), titulo="2do Parcial",
    )
    await _make_fecha(
        db_session, tenant.id, materia.id, cohorte.id,
        tipo_str="Parcial", numero=1, fecha_val=date(2026, 7, 5), titulo="1er Parcial",
    )
    await db_session.commit()

    from app.services.fecha_academica_service import FechaAcademicaService

    service = FechaAcademicaService(db_session, tenant.id)
    fragmento = await service.generar_fragmento_lms(materia.id, cohorte.id)

    # "1er Parcial" debe aparecer antes que "2do Parcial" en el fragmento
    pos1 = fragmento.index("1er Parcial")
    pos2 = fragmento.index("2do Parcial")
    assert pos1 < pos2, "Las fechas deben estar ordenadas ascendentemente"


# ---------------------------------------------------------------------------
# Task 7.3 — RED → GREEN: tests de endpoint (integración)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_endpoint_crear_fecha_201(db_session, test_engine):
    """Task 7.3 — POST /fechas-academicas crea correctamente → 201."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "tipo": "Parcial",
                "numero": 1,
                "fecha": "2026-07-15",
                "titulo": "1er Parcial Integrador",
                "periodo": "2026-1",
            },
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["tipo"] == "Parcial"
    assert data["numero"] == 1
    assert data["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_endpoint_crear_fecha_409_duplicado(db_session, test_engine):
    """Task 7.3 — POST /fechas-academicas retorna 409 si ya existe la combinación."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="Parcial", numero=1)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "tipo": "Parcial",
                "numero": 1,
                "fecha": "2026-08-01",
                "titulo": "1er Parcial Duplicado",
            },
        )

    assert resp.status_code == 409, resp.text


@pytest.mark.asyncio
async def test_endpoint_listar_fechas_200(db_session, test_engine):
    """Task 7.3 — GET /fechas-academicas lista y filtra correctamente."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="Parcial", numero=1, fecha_val=date(2026, 7, 15))
    await _make_fecha(db_session, tenant.id, materia.id, cohorte.id, tipo_str="TP", numero=1, fecha_val=date(2026, 6, 10))
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Sin filtros: retorna todas
        resp = await client.get(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 2

        # Con filtro por tipo
        resp_filtro = await client.get(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {token}"},
            params={"tipo": "Parcial"},
        )
        assert resp_filtro.status_code == 200
        assert len(resp_filtro.json()) == 1
        assert resp_filtro.json()[0]["tipo"] == "Parcial"


@pytest.mark.asyncio
async def test_endpoint_listar_fechas_vacio(db_session, test_engine):
    """Task 7.3 — GET /fechas-academicas retorna 200 con lista vacía si no hay fechas."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_endpoint_patch_fecha_200(db_session, test_engine):
    """Task 7.3 — PATCH /fechas-academicas/{id} actualiza parcialmente → 200."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    fecha_obj = await _make_fecha(db_session, tenant.id, materia.id, cohorte.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.patch(
            f"/api/v1/fechas-academicas/{fecha_obj.id}",
            headers={"Authorization": f"Bearer {token}"},
            json={"titulo": "1er Parcial Presencial (Modificado)"},
        )

    assert resp.status_code == 200, resp.text
    assert resp.json()["titulo"] == "1er Parcial Presencial (Modificado)"


@pytest.mark.asyncio
async def test_endpoint_delete_fecha_204(db_session, test_engine):
    """Task 7.3 — DELETE /fechas-academicas/{id} soft-delete → 204."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    fecha_obj = await _make_fecha(db_session, tenant.id, materia.id, cohorte.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete(
            f"/api/v1/fechas-academicas/{fecha_obj.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 204, resp.text


@pytest.mark.asyncio
async def test_endpoint_delete_fecha_404_inexistente(db_session, test_engine):
    """Task 7.3 — DELETE de ID inexistente → 404."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete(
            f"/api/v1/fechas-academicas/{uuid.uuid4()}",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 404, resp.text


@pytest.mark.asyncio
async def test_endpoint_fragmento_lms_con_fechas(db_session, test_engine):
    """Task 7.3 — GET /fechas-academicas/fragmento-lms retorna markdown válido."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    await _make_fecha(
        db_session, tenant.id, materia.id, cohorte.id,
        tipo_str="Parcial", numero=1, fecha_val=date(2026, 7, 15), titulo="1er Parcial",
    )
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/fechas-academicas/fragmento-lms",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
            },
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "fragmento" in data
    assert "Parcial" in data["fragmento"]
    assert "|" in data["fragmento"]


@pytest.mark.asyncio
async def test_endpoint_fragmento_lms_sin_fechas(db_session, test_engine):
    """Task 7.3 — GET /fragmento-lms retorna 200 con fragmento vacío si no hay fechas."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/fechas-academicas/fragmento-lms",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "materia_id": str(uuid.uuid4()),
                "cohorte_id": str(uuid.uuid4()),
            },
        )

    assert resp.status_code == 200, resp.text
    assert resp.json()["fragmento"] == ""


@pytest.mark.asyncio
async def test_endpoint_crear_fecha_403_sin_permiso(db_session, test_engine):
    """Task 7.3 — POST /fechas-academicas sin permiso → 403."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(uuid.uuid4()),
                "cohorte_id": str(uuid.uuid4()),
                "tipo": "Parcial",
                "numero": 1,
                "fecha": "2026-07-15",
                "titulo": "Test",
            },
        )

    assert resp.status_code == 403, resp.text


# ---------------------------------------------------------------------------
# Task 7.4 — RED → GREEN: aislamiento de tenant
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_aislamiento_tenant_no_ve_fechas_ajenas(db_session, test_engine):
    """Task 7.4 — usuario del tenant A no puede acceder a fechas del tenant B."""
    # Tenant A
    tenantA = await _make_tenant(db_session, "faA")
    usuarioA = await _make_usuario(db_session, tenantA.id)
    await _grant_permission(db_session, tenantA.id, usuarioA.id, "estructura:gestionar")
    # Tenant B
    tenantB = await _make_tenant(db_session, "faB")
    usuarioB = await _make_usuario(db_session, tenantB.id)
    carreraB = await _make_carrera(db_session, tenantB.id)
    cohorteB = await _make_cohorte(db_session, tenantB.id, carreraB.id)
    materiaB = await _make_materia(db_session, tenantB.id)
    fechaB = await _make_fecha(db_session, tenantB.id, materiaB.id, cohorteB.id)
    await db_session.commit()

    app = _make_app(test_engine)
    tokenA = _token(usuarioA.id, tenantA.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # DELETE sobre ID de B con token de A → 404 (no existe en tenant A)
        resp_delete = await client.delete(
            f"/api/v1/fechas-academicas/{fechaB.id}",
            headers={"Authorization": f"Bearer {tokenA}"},
        )

    assert resp_delete.status_code == 404, resp_delete.text


@pytest.mark.asyncio
async def test_aislamiento_tenant_listar_solo_propios(db_session, test_engine):
    """Task 7.4 — listar retorna únicamente fechas del tenant del usuario autenticado."""
    tenantA = await _make_tenant(db_session, "faLA")
    usuarioA = await _make_usuario(db_session, tenantA.id)
    carreraA = await _make_carrera(db_session, tenantA.id)
    cohorteA = await _make_cohorte(db_session, tenantA.id, carreraA.id)
    materiaA = await _make_materia(db_session, tenantA.id)
    await _make_fecha(db_session, tenantA.id, materiaA.id, cohorteA.id, titulo="Fecha de A")

    tenantB = await _make_tenant(db_session, "faLB")
    usuarioB = await _make_usuario(db_session, tenantB.id)
    carreraB = await _make_carrera(db_session, tenantB.id)
    cohorteB = await _make_cohorte(db_session, tenantB.id, carreraB.id)
    materiaB = await _make_materia(db_session, tenantB.id)
    await _make_fecha(db_session, tenantB.id, materiaB.id, cohorteB.id, titulo="Fecha de B")
    await db_session.commit()

    app = _make_app(test_engine)
    tokenA = _token(usuarioA.id, tenantA.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/fechas-academicas",
            headers={"Authorization": f"Bearer {tokenA}"},
        )

    assert resp.status_code == 200
    fechas = resp.json()
    # Solo retorna la fecha de A
    assert len(fechas) == 1
    assert fechas[0]["titulo"] == "Fecha de A"
