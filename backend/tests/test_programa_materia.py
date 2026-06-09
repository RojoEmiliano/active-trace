"""
tests/test_programa_materia.py — TDD tests para ProgramaMateria (C-17).

Strict TDD:
  Task 6.1 — tests de repositorio: crear, consultar activo, soft delete, upsert lógico
  Task 6.2 — tests de servicio: validación de pertenencia de entidades al tenant
  Task 6.3 — tests de endpoint (integración): POST crea, 403 sin permiso, 404 si no existe
  Task 6.4 — test de aislamiento de tenant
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
# Fixture de tablas — patrón _drop_all_clean del proyecto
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
    t = Tenant(
        slug=f"pm-{uuid.uuid4().hex[:8]}",
        nombre="PM Tenant",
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
        nombre="Materia PM",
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
        nombre="Carrera PM",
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


async def _make_programa(session, tenant_id, materia_id, carrera_id, cohorte_id, usuario_id, titulo="Prog 1"):
    from app.models.programa_materia import ProgramaMateria
    p = ProgramaMateria(
        materia_id=materia_id,
        carrera_id=carrera_id,
        cohorte_id=cohorte_id,
        titulo=titulo,
        referencia_archivo="https://bucket.example.com/prog1.pdf",
        cargado_por=usuario_id,
        cargado_at=datetime.now(timezone.utc),
    )
    p.tenant_id = tenant_id
    session.add(p)
    await session.flush()
    return p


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
# Task 6.1 — RED → GREEN: tests de repositorio
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_repo_crear_programa(db_session):
    """Task 6.1 — crear: repositorio persiste programa con tenant correcto."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    usuario = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    from app.models.programa_materia import ProgramaMateria
    from app.repositories.programa_materia_repository import ProgramaMateriaRepository

    repo = ProgramaMateriaRepository(db_session, tenant.id)
    nuevo = ProgramaMateria(
        materia_id=materia.id,
        carrera_id=carrera.id,
        cohorte_id=cohorte.id,
        titulo="Programa Algoritmos",
        referencia_archivo="https://storage.example.com/prog.pdf",
        cargado_por=usuario.id,
        cargado_at=datetime.now(timezone.utc),
    )
    resultado = await repo.crear_con_upsert(nuevo)
    await db_session.commit()

    assert resultado.id is not None
    assert resultado.tenant_id == tenant.id
    assert resultado.titulo == "Programa Algoritmos"


@pytest.mark.asyncio
async def test_repo_consultar_activo(db_session):
    """Task 6.1 — consultar activo: retorna el programa activo para la combinación."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    usuario = await _make_usuario(db_session, tenant.id)
    prog = await _make_programa(db_session, tenant.id, materia.id, carrera.id, cohorte.id, usuario.id)
    await db_session.commit()

    from app.repositories.programa_materia_repository import ProgramaMateriaRepository

    repo = ProgramaMateriaRepository(db_session, tenant.id)
    encontrado = await repo.get_activo(materia.id, carrera.id, cohorte.id)

    assert encontrado is not None
    assert encontrado.id == prog.id


@pytest.mark.asyncio
async def test_repo_consultar_activo_inexistente(db_session):
    """Task 6.1 — triangulación: get_activo retorna None si no hay programa."""
    tenant = await _make_tenant(db_session)
    await db_session.commit()

    from app.repositories.programa_materia_repository import ProgramaMateriaRepository

    repo = ProgramaMateriaRepository(db_session, tenant.id)
    resultado = await repo.get_activo(uuid.uuid4(), uuid.uuid4(), uuid.uuid4())

    assert resultado is None


@pytest.mark.asyncio
async def test_repo_soft_delete_programa(db_session):
    """Task 6.1 — soft delete: deleted_at se establece; get_activo ya no lo retorna."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    usuario = await _make_usuario(db_session, tenant.id)
    prog = await _make_programa(db_session, tenant.id, materia.id, carrera.id, cohorte.id, usuario.id)
    await db_session.commit()

    from app.repositories.programa_materia_repository import ProgramaMateriaRepository

    repo = ProgramaMateriaRepository(db_session, tenant.id)
    eliminado = await repo.soft_delete(prog.id)
    await db_session.commit()

    assert eliminado is True
    # Ya no aparece como activo
    activo = await repo.get_activo(materia.id, carrera.id, cohorte.id)
    assert activo is None


@pytest.mark.asyncio
async def test_repo_upsert_reemplaza_anterior(db_session):
    """Task 6.1 — upsert: cargar un nuevo programa soft-deletes el anterior."""
    tenant = await _make_tenant(db_session)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    materia = await _make_materia(db_session, tenant.id)
    usuario = await _make_usuario(db_session, tenant.id)
    prog1 = await _make_programa(db_session, tenant.id, materia.id, carrera.id, cohorte.id, usuario.id, titulo="V1")
    await db_session.commit()

    from app.models.programa_materia import ProgramaMateria
    from app.repositories.programa_materia_repository import ProgramaMateriaRepository

    repo = ProgramaMateriaRepository(db_session, tenant.id)
    prog2 = ProgramaMateria(
        materia_id=materia.id,
        carrera_id=carrera.id,
        cohorte_id=cohorte.id,
        titulo="V2",
        referencia_archivo="https://storage.example.com/prog_v2.pdf",
        cargado_por=usuario.id,
        cargado_at=datetime.now(timezone.utc),
    )
    await repo.crear_con_upsert(prog2)
    await db_session.commit()

    # El programa activo ahora es V2
    activo = await repo.get_activo(materia.id, carrera.id, cohorte.id)
    assert activo is not None
    assert activo.titulo == "V2"
    assert activo.id != prog1.id

    # El anterior fue soft-deleted
    await db_session.refresh(prog1)
    assert prog1.deleted_at is not None


# ---------------------------------------------------------------------------
# Task 6.2 — RED → GREEN: tests de servicio
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_servicio_crear_valida_materia_no_encontrada(db_session):
    """Task 6.2 — servicio lanza 404 si materia no existe en el tenant."""
    from fastapi import HTTPException
    from app.schemas.programas import ProgramaMateriaCreate
    from app.services.programa_materia_service import ProgramaMateriaService

    tenant_id = uuid.uuid4()
    service = ProgramaMateriaService(db_session, tenant_id)

    with pytest.raises(HTTPException) as exc_info:
        await service.crear(
            ProgramaMateriaCreate(
                materia_id=uuid.uuid4(),
                carrera_id=uuid.uuid4(),
                cohorte_id=uuid.uuid4(),
                titulo="Test",
                referencia_archivo="https://example.com/file",
            ),
            actor_id=uuid.uuid4(),
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_servicio_crear_valida_carrera_no_encontrada(db_session):
    """Task 6.2 — triangulación: servicio lanza 404 si carrera no existe en el tenant."""
    from fastapi import HTTPException
    from app.schemas.programas import ProgramaMateriaCreate
    from app.services.programa_materia_service import ProgramaMateriaService

    tenant = await _make_tenant(db_session)
    materia = await _make_materia(db_session, tenant.id)
    await db_session.commit()

    service = ProgramaMateriaService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.crear(
            ProgramaMateriaCreate(
                materia_id=materia.id,
                carrera_id=uuid.uuid4(),  # no existe
                cohorte_id=uuid.uuid4(),
                titulo="Test",
                referencia_archivo="https://example.com/file",
            ),
            actor_id=uuid.uuid4(),
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_servicio_eliminar_404_no_encontrado(db_session):
    """Task 6.2 — servicio lanza 404 al eliminar ID inexistente."""
    from fastapi import HTTPException
    from app.services.programa_materia_service import ProgramaMateriaService

    tenant = await _make_tenant(db_session)
    await db_session.commit()

    service = ProgramaMateriaService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.eliminar(uuid.uuid4())

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_servicio_obtener_activo_404(db_session):
    """Task 6.2 — servicio lanza 404 si no hay programa activo."""
    from fastapi import HTTPException
    from app.services.programa_materia_service import ProgramaMateriaService

    tenant = await _make_tenant(db_session)
    await db_session.commit()

    service = ProgramaMateriaService(db_session, tenant.id)

    with pytest.raises(HTTPException) as exc_info:
        await service.obtener_activo(uuid.uuid4(), uuid.uuid4(), uuid.uuid4())

    assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Task 6.3 — RED → GREEN: tests de endpoint (integración)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_endpoint_crear_programa_201(db_session, test_engine):
    """Task 6.3 — POST /programas crea correctamente → 201."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/programas",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "carrera_id": str(carrera.id),
                "cohorte_id": str(cohorte.id),
                "titulo": "Programa Algoritmos 2026",
                "referencia_archivo": "https://bucket.s3.example.com/prog.pdf",
            },
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["titulo"] == "Programa Algoritmos 2026"
    assert data["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_endpoint_crear_programa_403_sin_permiso(db_session, test_engine):
    """Task 6.3 — POST /programas sin permiso → 403."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/programas",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(uuid.uuid4()),
                "carrera_id": str(uuid.uuid4()),
                "cohorte_id": str(uuid.uuid4()),
                "titulo": "Test",
                "referencia_archivo": "https://example.com/f",
            },
        )

    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_endpoint_get_programa_404_inexistente(db_session, test_engine):
    """Task 6.3 — GET /programas retorna 404 si no existe programa activo."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)
    mid, cid, koid = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/programas",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "materia_id": str(mid),
                "carrera_id": str(cid),
                "cohorte_id": str(koid),
            },
        )

    assert resp.status_code == 404, resp.text


@pytest.mark.asyncio
async def test_endpoint_delete_programa_204(db_session, test_engine):
    """Task 6.3 — DELETE /programas/{id} soft-deletes → 204."""
    tenant = await _make_tenant(db_session)
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "estructura:gestionar")
    materia = await _make_materia(db_session, tenant.id)
    carrera = await _make_carrera(db_session, tenant.id)
    cohorte = await _make_cohorte(db_session, tenant.id, carrera.id)
    prog = await _make_programa(db_session, tenant.id, materia.id, carrera.id, cohorte.id, usuario.id)
    await db_session.commit()

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete(
            f"/api/v1/programas/{prog.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 204, resp.text


# ---------------------------------------------------------------------------
# Task 6.4 — RED → GREEN: aislamiento de tenant
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_aislamiento_tenant_no_ve_programas_ajenos(db_session, test_engine):
    """Task 6.4 — usuario del tenant A no puede ver programas del tenant B."""
    # Tenant A
    tenantA = await _make_tenant(db_session)
    usuarioA = await _make_usuario(db_session, tenantA.id)
    materiaA = await _make_materia(db_session, tenantA.id)
    carreraA = await _make_carrera(db_session, tenantA.id)
    cohorteA = await _make_cohorte(db_session, tenantA.id, carreraA.id)
    # Tenant B
    tenantB = await _make_tenant(db_session)
    usuarioB = await _make_usuario(db_session, tenantB.id)
    materiaB = await _make_materia(db_session, tenantB.id)
    carreraB = await _make_carrera(db_session, tenantB.id)
    cohorteB = await _make_cohorte(db_session, tenantB.id, carreraB.id)

    await _make_programa(db_session, tenantB.id, materiaB.id, carreraB.id, cohorteB.id, usuarioB.id)
    await db_session.commit()

    app = _make_app(test_engine)
    # Usuario A intenta obtener el programa con las IDs de B
    tokenA = _token(usuarioA.id, tenantA.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/programas",
            headers={"Authorization": f"Bearer {tokenA}"},
            params={
                "materia_id": str(materiaB.id),
                "carrera_id": str(carreraB.id),
                "cohorte_id": str(cohorteB.id),
            },
        )

    # El programa existe pero pertenece a tenant B — para A no existe → 404
    assert resp.status_code == 404, resp.text
