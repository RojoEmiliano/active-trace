"""
tests/test_analisis_router.py — Tests de integración para /api/v1/analisis y /api/v1/monitores (C-11).

Valida:
  Task 7.7: sin permiso → 403; con permiso → 200
  Task 7.8: exportación CSV → Content-Type: text/csv + Content-Disposition: attachment
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Fixtures de DB
# ---------------------------------------------------------------------------


async def _drop_all_clean(conn) -> None:
    """drop_all + drop leftover PostgreSQL ENUM types that SQLAlchemy misses."""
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


@pytest_asyncio.fixture
async def tenant(db_session):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(slug=f"ra-{uuid.uuid4().hex[:8]}", nombre="Analisis T", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.commit()
    return t


@pytest_asyncio.fixture
async def base_ctx(db_session, tenant):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.asignacion import Asignacion
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado
    from app.models.rol import Rol
    from app.models.usuario import Usuario

    mat = Materia(tenant_id=tenant.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Mat", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=tenant.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Car", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(
        tenant_id=tenant.id, carrera_id=carr.id, nombre=f"K{uuid.uuid4().hex[:4]}",
        anio=2025, vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    db_session.add(coh)
    await db_session.flush()

    rol = Rol(tenant_id=tenant.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(rol)
    await db_session.flush()

    email = f"act-{uuid.uuid4().hex[:8]}@t.com"
    actor = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant.id,
    )
    db_session.add(actor)
    await db_session.flush()

    asig = Asignacion(
        tenant_id=tenant.id, usuario_id=actor.id, rol_id=rol.id,
        materia_id=mat.id, cohorte_id=coh.id, desde=date.today(),
    )
    db_session.add(asig)
    await db_session.commit()

    return {"mat": mat, "coh": coh, "asig": asig, "actor": actor, "rol": rol}


async def _make_user_con_permiso(db_session, tenant_obj, permiso_nombre):
    """Crea un usuario con el permiso dado via rol+asignacion."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"perm-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant_obj.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    rol_repo = RolRepository(db_session, tenant_obj.id)

    r = await rol_repo.create(f"ROL_CON_PERM_{uuid.uuid4().hex[:6]}")
    await db_session.flush()

    p = await perm_repo.get_by_nombre(permiso_nombre)
    if p is None:
        p = Permiso(nombre=permiso_nombre)
        db_session.add(p)
        await db_session.flush()

    await rol_repo.add_permiso(r.id, p.id)
    await rol_repo.asignar_rol(u.id, r.id)
    await db_session.commit()
    return u


async def _make_user_sin_permiso(db_session, tenant_obj):
    """Crea un usuario sin ningún permiso."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario

    email = f"noperm-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant_obj.id,
    )
    db_session.add(u)
    await db_session.commit()
    return u


def _headers(user_id, tenant_id):
    from app.core.security import create_access_token
    token = create_access_token(str(user_id), str(tenant_id), roles=[])
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def http_client(test_engine, app):
    from app.core.database import get_db

    async def override_get_db():
        factory = async_sessionmaker(
            bind=test_engine, class_=AsyncSession, expire_on_commit=False,
            autoflush=False, autocommit=False,
        )
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Task 7.7: Sin permiso → 403; con permiso → 200
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_atrasados_sin_permiso_retorna_403(db_session, tenant, base_ctx, http_client):
    """RED → GREEN: GET /atrasados sin permiso → 403."""
    user = await _make_user_sin_permiso(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/atrasados",
        params={"materia_id": str(base_ctx["mat"].id), "cohorte_id": str(base_ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_atrasados_con_permiso_retorna_200(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /atrasados con permiso atrasados:ver → 200."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/atrasados",
        params={"materia_id": str(base_ctx["mat"].id), "cohorte_id": str(base_ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_ranking_sin_permiso_retorna_403(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /ranking sin permiso → 403."""
    user = await _make_user_sin_permiso(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/ranking",
        params={"materia_id": str(base_ctx["mat"].id), "cohorte_id": str(base_ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_ranking_con_permiso_retorna_200(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /ranking con permiso → 200."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/ranking",
        params={"materia_id": str(base_ctx["mat"].id), "cohorte_id": str(base_ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_reporte_sin_permiso_retorna_403(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /reporte sin permiso → 403."""
    user = await _make_user_sin_permiso(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/reporte",
        params={"materia_id": str(base_ctx["mat"].id), "cohorte_id": str(base_ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_reporte_con_permiso_retorna_200(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /reporte con permiso → 200 y sin_datos=true cuando no hay datos."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/reporte",
        params={"materia_id": str(base_ctx["mat"].id), "cohorte_id": str(base_ctx["coh"].id)},
        headers=headers,
    )

    assert resp.status_code == 200
    body = resp.json()
    assert "sin_datos" in body
    assert body["sin_datos"] is True  # Sin datos cargados


# ---------------------------------------------------------------------------
# Task 7.8: Exportación CSV
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notas_finales_formato_csv_retorna_csv(db_session, tenant, base_ctx, http_client):
    """RED → GREEN: GET /notas-finales?formato=csv → Content-Type: text/csv."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/notas-finales",
        params={
            "materia_id": str(base_ctx["mat"].id),
            "cohorte_id": str(base_ctx["coh"].id),
            "formato": "csv",
        },
        headers=headers,
    )

    assert resp.status_code == 200
    assert "text/csv" in resp.headers.get("content-type", "")
    assert "attachment" in resp.headers.get("content-disposition", "")


@pytest.mark.asyncio
async def test_tps_sin_corregir_formato_csv_retorna_csv(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /tps-sin-corregir?formato=csv → Content-Type: text/csv con attachment."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/tps-sin-corregir",
        params={
            "materia_id": str(base_ctx["mat"].id),
            "asignacion_id": str(base_ctx["asig"].id),
            "formato": "csv",
        },
        headers=headers,
    )

    assert resp.status_code == 200
    assert "text/csv" in resp.headers.get("content-type", "")
    assert "attachment" in resp.headers.get("content-disposition", "")
    assert "notas_finales" not in resp.headers.get("content-disposition", "")  # es tps, no notas


@pytest.mark.asyncio
async def test_notas_finales_csv_tiene_header_correcto(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: CSV de notas finales tiene encabezados correctos."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get(
        "/api/v1/analisis/notas-finales",
        params={
            "materia_id": str(base_ctx["mat"].id),
            "cohorte_id": str(base_ctx["coh"].id),
            "formato": "csv",
        },
        headers=headers,
    )

    assert resp.status_code == 200
    content = resp.text
    first_line = content.split("\n")[0] if content else ""
    assert "entrada_padron_id" in first_line
    assert "nota_promedio" in first_line


@pytest.mark.asyncio
async def test_monitores_seguimiento_sin_permiso_retorna_403(db_session, tenant, http_client):
    """TRIANGULATE: GET /monitores/seguimiento sin permiso → 403."""
    user = await _make_user_sin_permiso(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get("/api/v1/monitores/seguimiento", headers=headers)

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_monitores_seguimiento_con_permiso_retorna_200(db_session, tenant, base_ctx, http_client):
    """TRIANGULATE: GET /monitores/seguimiento con permiso → 200."""
    user = await _make_user_con_permiso(db_session, tenant, "atrasados:ver")
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get("/api/v1/monitores/seguimiento", headers=headers)

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_monitores_general_sin_permiso_retorna_403(db_session, tenant, http_client):
    """TRIANGULATE: GET /monitores/general sin permiso → 403."""
    user = await _make_user_sin_permiso(db_session, tenant)
    headers = _headers(user.id, tenant.id)

    resp = await http_client.get("/api/v1/monitores/general", headers=headers)

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_monitores_general_con_permiso_pero_rol_tutor_retorna_403(
    db_session, tenant, base_ctx, http_client
):
    """TRIANGULATE: /general con permiso pero rol TUTOR → 403 (verificado en Service)."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.asignacion import Asignacion
    from app.models.permiso import Permiso
    from app.models.rol import Rol
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    # Crear usuario con atrasados:ver pero rol nombrado TUTOR
    email = f"tutor-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    rol_repo = RolRepository(db_session, tenant.id)
    r = await rol_repo.create("TUTOR")
    await db_session.flush()

    p = await perm_repo.get_by_nombre("atrasados:ver")
    if p is None:
        p = Permiso(nombre="atrasados:ver")
        db_session.add(p)
        await db_session.flush()
    await rol_repo.add_permiso(r.id, p.id)
    await rol_repo.asignar_rol(u.id, r.id)
    await db_session.commit()

    headers = _headers(u.id, tenant.id)
    resp = await http_client.get("/api/v1/monitores/general", headers=headers)

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_monitores_general_con_rol_coordinador_retorna_200(
    db_session, tenant, base_ctx, http_client
):
    """TRIANGULATE: /general con rol COORDINADOR y permiso → 200."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.permiso import Permiso
    from app.models.usuario import Usuario
    from app.repositories.permiso_repo import PermisoRepository
    from app.repositories.rol_repo import RolRepository

    email = f"coord-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=tenant.id,
    )
    db_session.add(u)
    await db_session.flush()

    perm_repo = PermisoRepository(db_session)
    rol_repo = RolRepository(db_session, tenant.id)
    r = await rol_repo.create("COORDINADOR")
    await db_session.flush()

    p = await perm_repo.get_by_nombre("atrasados:ver")
    if p is None:
        p = Permiso(nombre="atrasados:ver")
        db_session.add(p)
        await db_session.flush()
    await rol_repo.add_permiso(r.id, p.id)
    await rol_repo.asignar_rol(u.id, r.id)
    await db_session.commit()

    headers = _headers(u.id, tenant.id)
    resp = await http_client.get("/api/v1/monitores/general", headers=headers)

    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
