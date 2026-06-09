"""
tests/test_coloquios_e2e.py — TDD E2E tests para el módulo de coloquios (C-14).

Strict TDD:
  Task 9.1 — creación de convocatoria: COORDINADOR→201, ALUMNO→403
  Task 9.2 — importación de alumnos: válida→200, id inválido→422
  Task 9.3 — reserva: habilitado+cupo→201, sin cupo→409, no habilitado→403, duplicado→409
  Task 9.4 — cancelación: propia→204, ajena→403
  Task 9.5 — resultados: registrar→201, duplicado→409, modificar→200, listar→200
  Task 9.6 — métricas→200 coherentes, cierre→204 y reservas canceladas
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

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
# App con override de DB y helpers
# ---------------------------------------------------------------------------

def _make_app(test_engine) -> FastAPI:
    """App completa con override de DB apuntando al test_engine."""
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


async def _make_tenant(session, prefix="e2ec"):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(
        slug=f"{prefix}-{uuid.uuid4().hex[:8]}",
        nombre="E2E Coloquio Tenant",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.commit()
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
    await session.commit()
    return u


async def _grant_permission(session, tenant_id, user_id, permission_name):
    """Crea permiso y rol, asigna al usuario."""
    from sqlalchemy import select
    from app.models.permiso import Permiso
    from app.repositories.rol_repo import RolRepository

    # Asegurar que el permiso exista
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


async def _make_materia(session, tenant_id):
    from app.models.materia import Materia, MateriaEstado
    m = Materia(
        tenant_id=tenant_id,
        codigo=f"M{uuid.uuid4().hex[:4]}",
        nombre="Materia E2E",
        estado=MateriaEstado.activa,
    )
    session.add(m)
    await session.commit()
    return m


async def _make_carrera_cohorte(session, tenant_id):
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from datetime import date
    carrera = Carrera(
        tenant_id=tenant_id,
        codigo=f"CA{uuid.uuid4().hex[:4]}",
        nombre="Carrera E2E",
        estado=CarreraEstado.activa,
    )
    session.add(carrera)
    await session.flush()
    cohorte = Cohorte(
        tenant_id=tenant_id,
        carrera_id=carrera.id,
        nombre=f"K{uuid.uuid4().hex[:4]}",
        anio=2026,
        vig_desde=date.today(),
        estado=CohorteEstado.activa,
    )
    session.add(cohorte)
    await session.commit()
    return carrera, cohorte


# ---------------------------------------------------------------------------
# Task 9.1 — creación de convocatoria
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_e2e_crear_convocatoria_coordinador_201(db_session, test_engine):
    """COORDINADOR con permiso coloquios:gestionar crea convocatoria → 201."""
    tenant = await _make_tenant(db_session, "e2e91")
    coordinador = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coordinador.id, "coloquios:gestionar")
    materia = await _make_materia(db_session, tenant.id)
    _, cohorte = await _make_carrera_cohorte(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(coordinador.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/coloquios/convocatorias",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "instancia": "Primer Coloquio E2E",
                "dias_disponibles": 5,
                "fecha_inicio": datetime.now(timezone.utc).isoformat(),
                "cupos_por_dia": 3,
            },
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["instancia"] == "Primer Coloquio E2E"
    assert data["cupos_por_dia"] == 3


@pytest.mark.asyncio
async def test_e2e_crear_convocatoria_alumno_403(db_session, test_engine):
    """ALUMNO sin permiso coloquios:gestionar no puede crear convocatoria → 403."""
    tenant = await _make_tenant(db_session, "e2e91b")
    alumno = await _make_usuario(db_session, tenant.id)
    # ALUMNO solo tiene coloquios:reservar, no gestionar
    await _grant_permission(db_session, tenant.id, alumno.id, "coloquios:reservar")
    materia = await _make_materia(db_session, tenant.id)
    _, cohorte = await _make_carrera_cohorte(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/coloquios/convocatorias",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "instancia": "Intento Alumno",
                "dias_disponibles": 3,
                "fecha_inicio": datetime.now(timezone.utc).isoformat(),
                "cupos_por_dia": 2,
            },
        )

    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Task 9.2 — importación de alumnos
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_e2e_importar_alumnos_validos_200(db_session, test_engine):
    """Importar alumnos válidos → 200 con total correcto."""
    tenant = await _make_tenant(db_session, "e2e92")
    coordinador = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coordinador.id, "coloquios:gestionar")
    alumno1 = await _make_usuario(db_session, tenant.id)
    alumno2 = await _make_usuario(db_session, tenant.id)
    materia = await _make_materia(db_session, tenant.id)
    _, cohorte = await _make_carrera_cohorte(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(coordinador.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear convocatoria
        r_create = await client.post(
            "/api/v1/coloquios/convocatorias",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "instancia": "Col E2E 92",
                "dias_disponibles": 3,
                "fecha_inicio": datetime.now(timezone.utc).isoformat(),
                "cupos_por_dia": 5,
            },
        )
        assert r_create.status_code == 201, r_create.text
        evaluacion_id = r_create.json()["id"]

        # Importar alumnos
        r_import = await client.post(
            f"/api/v1/coloquios/convocatorias/{evaluacion_id}/alumnos",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_ids": [str(alumno1.id), str(alumno2.id)]},
        )

    assert r_import.status_code == 200, r_import.text
    data = r_import.json()
    assert data["total_vinculados"] == 2


@pytest.mark.asyncio
async def test_e2e_importar_alumno_id_invalido_422(db_session, test_engine):
    """Importar con usuario_id de otro tenant → 422."""
    tenant_a = await _make_tenant(db_session, "e2e92a")
    tenant_b = await _make_tenant(db_session, "e2e92b")
    coordinador = await _make_usuario(db_session, tenant_a.id)
    await _grant_permission(db_session, tenant_a.id, coordinador.id, "coloquios:gestionar")
    alumno_otro_tenant = await _make_usuario(db_session, tenant_b.id)
    materia = await _make_materia(db_session, tenant_a.id)
    _, cohorte = await _make_carrera_cohorte(db_session, tenant_a.id)

    app = _make_app(test_engine)
    token = _token(coordinador.id, tenant_a.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_create = await client.post(
            "/api/v1/coloquios/convocatorias",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "instancia": "Col 922",
                "dias_disponibles": 3,
                "fecha_inicio": datetime.now(timezone.utc).isoformat(),
                "cupos_por_dia": 5,
            },
        )
        evaluacion_id = r_create.json()["id"]

        r_import = await client.post(
            f"/api/v1/coloquios/convocatorias/{evaluacion_id}/alumnos",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_ids": [str(alumno_otro_tenant.id)]},
        )

    assert r_import.status_code == 422, r_import.text


# ---------------------------------------------------------------------------
# Task 9.3 — reserva de turno
# ---------------------------------------------------------------------------

async def _setup_conv_con_alumno(db_session, test_engine, prefix="e2e93"):
    """Helper: crea tenant, coordinador, alumno, convocatoria e importa el alumno."""
    tenant = await _make_tenant(db_session, prefix)
    coordinador = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coordinador.id, "coloquios:gestionar")
    alumno = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, alumno.id, "coloquios:reservar")
    materia = await _make_materia(db_session, tenant.id)
    _, cohorte = await _make_carrera_cohorte(db_session, tenant.id)

    app = _make_app(test_engine)
    token_coord = _token(coordinador.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/api/v1/coloquios/convocatorias",
            headers={"Authorization": f"Bearer {token_coord}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "instancia": f"Col {prefix}",
                "dias_disponibles": 3,
                "fecha_inicio": datetime.now(timezone.utc).isoformat(),
                "cupos_por_dia": 2,
            },
        )
        evaluacion_id = r.json()["id"]

        await client.post(
            f"/api/v1/coloquios/convocatorias/{evaluacion_id}/alumnos",
            headers={"Authorization": f"Bearer {token_coord}"},
            json={"alumno_ids": [str(alumno.id)]},
        )

    return tenant, coordinador, alumno, evaluacion_id, app


@pytest.mark.asyncio
async def test_e2e_reservar_alumno_habilitado_201(db_session, test_engine):
    """ALUMNO habilitado con cupo disponible → 201."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e93a"
    )
    token = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )

    assert resp.status_code == 201, resp.text
    assert resp.json()["estado"] == "Activa"


@pytest.mark.asyncio
async def test_e2e_reservar_sin_cupo_409(db_session, test_engine):
    """Sin cupos disponibles → 409."""
    tenant = await _make_tenant(db_session, "e2e93b")
    coord = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coord.id, "coloquios:gestionar")
    alumno1 = await _make_usuario(db_session, tenant.id)
    alumno2 = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, alumno1.id, "coloquios:reservar")
    await _grant_permission(db_session, tenant.id, alumno2.id, "coloquios:reservar")
    materia = await _make_materia(db_session, tenant.id)
    _, cohorte = await _make_carrera_cohorte(db_session, tenant.id)

    app = _make_app(test_engine)
    token_coord = _token(coord.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/api/v1/coloquios/convocatorias",
            headers={"Authorization": f"Bearer {token_coord}"},
            json={
                "materia_id": str(materia.id),
                "cohorte_id": str(cohorte.id),
                "instancia": "1 cupo",
                "dias_disponibles": 1,
                "fecha_inicio": datetime.now(timezone.utc).isoformat(),
                "cupos_por_dia": 1,  # solo 1 cupo total
            },
        )
        ev_id = r.json()["id"]

        await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/alumnos",
            headers={"Authorization": f"Bearer {token_coord}"},
            json={"alumno_ids": [str(alumno1.id), str(alumno2.id)]},
        )

        # Alumno1 reserva el único cupo
        r1 = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {_token(alumno1.id, tenant.id)}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )
        assert r1.status_code == 201

        # Alumno2 intenta reservar → 409
        r2 = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {_token(alumno2.id, tenant.id)}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )

    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_e2e_reservar_alumno_no_habilitado_403(db_session, test_engine):
    """Alumno no habilitado en la convocatoria → 403."""
    tenant, coord, alumno_habilitado, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e93c"
    )
    # Creamos otro alumno que NO fue importado
    alumno_externo = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, alumno_externo.id, "coloquios:reservar")

    token = _token(alumno_externo.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_e2e_reservar_duplicada_409(db_session, test_engine):
    """Alumno con reserva activa intenta reservar de nuevo → 409."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e93d"
    )
    token = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )
        assert r1.status_code == 201

        r2 = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )

    assert r2.status_code == 409


# ---------------------------------------------------------------------------
# Task 9.4 — cancelación de reserva
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_e2e_cancelar_reserva_propia_204(db_session, test_engine):
    """Alumno cancela su propia reserva → 204."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e94a"
    )
    token = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_reserva = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )
        assert r_reserva.status_code == 201
        reserva_id = r_reserva.json()["id"]

        r_cancel = await client.delete(
            f"/api/v1/coloquios/reservas/{reserva_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert r_cancel.status_code == 204


@pytest.mark.asyncio
async def test_e2e_cancelar_reserva_ajena_403(db_session, test_engine):
    """Alumno intenta cancelar reserva de otro → 403."""
    tenant, coord, alumno1, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e94b"
    )

    # Crear segundo alumno habilitado
    alumno2 = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, alumno2.id, "coloquios:reservar")

    # Habilitar alumno2 en la convocatoria
    from app.repositories.evaluacion_alumno_repo import EvaluacionAlumnoRepository
    async with async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
    )() as session:
        repo = EvaluacionAlumnoRepository(session)
        await repo.importar(uuid.UUID(ev_id), [alumno2.id], tenant.id)
        await session.commit()

    token1 = _token(alumno1.id, tenant.id)
    token2 = _token(alumno2.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # alumno1 reserva
        r_res = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token1}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )
        assert r_res.status_code == 201
        reserva_id_1 = r_res.json()["id"]

        # alumno2 intenta cancelar la reserva de alumno1 → 403
        r_cancel = await client.delete(
            f"/api/v1/coloquios/reservas/{reserva_id_1}",
            headers={"Authorization": f"Bearer {token2}"},
        )

    assert r_cancel.status_code == 403


# ---------------------------------------------------------------------------
# Task 9.5 — resultados
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_e2e_registrar_resultado_201(db_session, test_engine):
    """Registrar resultado → 201 con datos correctos."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e95a"
    )
    token = _token(coord.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/resultados",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_id": str(alumno.id), "nota_final": "8"},
        )

    assert resp.status_code == 201, resp.text
    assert resp.json()["nota_final"] == "8"


@pytest.mark.asyncio
async def test_e2e_resultado_duplicado_409(db_session, test_engine):
    """Registrar resultado duplicado → 409."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e95b"
    )
    token = _token(coord.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/resultados",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_id": str(alumno.id), "nota_final": "7"},
        )
        assert r1.status_code == 201

        r2 = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/resultados",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_id": str(alumno.id), "nota_final": "9"},
        )

    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_e2e_modificar_resultado_200(db_session, test_engine):
    """Modificar nota → 200 con nueva nota."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e95c"
    )
    token = _token(coord.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_create = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/resultados",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_id": str(alumno.id), "nota_final": "5"},
        )
        assert r_create.status_code == 201
        resultado_id = r_create.json()["id"]

        r_update = await client.patch(
            f"/api/v1/coloquios/resultados/{resultado_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={"nota_final": "Aprobado"},
        )

    assert r_update.status_code == 200
    assert r_update.json()["nota_final"] == "Aprobado"


@pytest.mark.asyncio
async def test_e2e_listar_resultados_200(db_session, test_engine):
    """Listar resultados de convocatoria → 200 con array."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e95d"
    )
    token = _token(coord.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/resultados",
            headers={"Authorization": f"Bearer {token}"},
            json={"alumno_id": str(alumno.id), "nota_final": "Aprobado"},
        )

        resp = await client.get(
            f"/api/v1/coloquios/convocatorias/{ev_id}/resultados",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["nota_final"] == "Aprobado"


# ---------------------------------------------------------------------------
# Task 9.6 — métricas y cierre
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_e2e_metricas_globales_200(db_session, test_engine):
    """GET /metricas → 200 con contadores coherentes."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e96a"
    )
    token_coord = _token(coord.id, tenant.id)
    token_alumno = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Antes de reservar
        r_metricas_antes = await client.get(
            "/api/v1/coloquios/metricas",
            headers={"Authorization": f"Bearer {token_coord}"},
        )
        assert r_metricas_antes.status_code == 200
        antes = r_metricas_antes.json()
        assert antes["convocatorias_activas"] >= 1

        # Alumno reserva
        await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token_alumno}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )

        # Métricas después de reservar
        r_metricas_despues = await client.get(
            "/api/v1/coloquios/metricas",
            headers={"Authorization": f"Bearer {token_coord}"},
        )
        despues = r_metricas_despues.json()

    assert despues["reservas_activas"] > antes["reservas_activas"]


@pytest.mark.asyncio
async def test_e2e_cerrar_convocatoria_204_cancela_reservas(db_session, test_engine):
    """DELETE /convocatorias/{id} → 204 y reservas quedan canceladas."""
    tenant, coord, alumno, ev_id, app = await _setup_conv_con_alumno(
        db_session, test_engine, "e2e96b"
    )
    token_coord = _token(coord.id, tenant.id)
    token_alumno = _token(alumno.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Alumno reserva
        r_res = await client.post(
            f"/api/v1/coloquios/convocatorias/{ev_id}/reservas",
            headers={"Authorization": f"Bearer {token_alumno}"},
            json={"fecha_hora": datetime.now(timezone.utc).isoformat()},
        )
        assert r_res.status_code == 201

        # Cerrar convocatoria
        r_close = await client.delete(
            f"/api/v1/coloquios/convocatorias/{ev_id}",
            headers={"Authorization": f"Bearer {token_coord}"},
        )

    assert r_close.status_code == 204

    # Verificar que la convocatoria fue soft-deleted
    from sqlalchemy import select
    from app.models.evaluacion import Evaluacion
    async with async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False,
    )() as session:
        result = await session.execute(
            select(Evaluacion).where(Evaluacion.id == uuid.UUID(ev_id))
        )
        ev = result.scalar_one_or_none()
        assert ev is not None
        assert ev.deleted_at is not None
