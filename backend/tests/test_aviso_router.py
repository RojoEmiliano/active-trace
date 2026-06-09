"""
tests/test_aviso_router.py — TDD E2E tests para el módulo de avisos (C-15).

Strict TDD (Tasks 7.1–7.7):
  7.1 RED→GREEN: test_crear_aviso_403_sin_permiso
                 test_crear_aviso_201_con_permiso
  7.2 RED→GREEN: test_feed_solo_avisos_vigentes
  7.3 RED→GREEN: test_tenant_isolation_feed
  7.4 RED→GREEN: test_ack_200_idempotente
  7.5 RED→GREEN: test_ack_404_aviso_otro_tenant
  7.6 RED→GREEN: test_soft_delete_aviso_no_aparece_en_feed
  7.7 RED→GREEN: test_contadores_403_sin_permiso
                 test_contadores_200_con_valores_correctos
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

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


# ---------------------------------------------------------------------------
# Helpers de datos
# ---------------------------------------------------------------------------

async def _make_tenant(session, prefix="av"):
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(
        slug=f"{prefix}-{uuid.uuid4().hex[:8]}",
        nombre="Test Aviso Tenant",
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


def _ahora():
    return datetime.now(timezone.utc)


def _hace_una_hora():
    return _ahora() - timedelta(hours=1)


def _ayer():
    return _ahora() - timedelta(days=1)


def _aviso_payload(
    alcance="Global",
    titulo="Test Aviso",
    requiere_ack=False,
    inicio_en=None,
    fin_en=None,
    **kwargs,
) -> dict:
    payload = {
        "titulo": titulo,
        "cuerpo": "Cuerpo de prueba",
        "alcance": alcance,
        "inicio_en": (inicio_en or _hace_una_hora()).isoformat(),
        "requiere_ack": requiere_ack,
    }
    if fin_en:
        payload["fin_en"] = fin_en.isoformat()
    payload.update(kwargs)
    return payload


# ---------------------------------------------------------------------------
# Task 7.1 — RBAC en POST /
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_crear_aviso_403_sin_permiso(db_session, test_engine):
    """POST /api/v1/avisos/ sin permiso avisos:publicar → 403."""
    tenant = await _make_tenant(db_session, "av71a")
    usuario = await _make_usuario(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {token}"},
            json=_aviso_payload(),
        )

    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_crear_aviso_201_con_permiso(db_session, test_engine):
    """POST /api/v1/avisos/ con permiso avisos:publicar → 201."""
    tenant = await _make_tenant(db_session, "av71b")
    usuario = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, usuario.id, "avisos:publicar")

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {token}"},
            json=_aviso_payload(titulo="Aviso Creado"),
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["titulo"] == "Aviso Creado"
    assert "id" in data


# ---------------------------------------------------------------------------
# Task 7.2 — GET / solo avisos vigentes
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_feed_solo_avisos_vigentes(db_session, test_engine):
    """GET /api/v1/avisos/ retorna solo avisos dentro de la ventana de vigencia."""
    tenant = await _make_tenant(db_session, "av72")
    coord = await _make_usuario(db_session, tenant.id)
    lector = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coord.id, "avisos:publicar")

    app = _make_app(test_engine)
    coord_token = _token(coord.id, tenant.id)
    lector_token = _token(lector.id, tenant.id)

    # Crear aviso vigente
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {coord_token}"},
            json=_aviso_payload(titulo="Vigente"),
        )
    assert resp.status_code == 201, resp.text

    # Crear aviso vencido (fin_en en el pasado)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp2 = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {coord_token}"},
            json=_aviso_payload(
                titulo="Vencido",
                inicio_en=_ahora() - timedelta(days=2),
                fin_en=_ayer(),
            ),
        )
    assert resp2.status_code == 201, resp2.text

    # Feed del lector
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        feed_resp = await client.get(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {lector_token}"},
        )
    assert feed_resp.status_code == 200, feed_resp.text
    feed = feed_resp.json()
    titulos = [a["titulo"] for a in feed]
    assert "Vigente" in titulos
    assert "Vencido" not in titulos


# ---------------------------------------------------------------------------
# Task 7.3 — Tenant isolation en feed
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_tenant_isolation_feed(db_session, test_engine):
    """Aviso de tenant A no aparece en feed de usuario de tenant B."""
    tenant_a = await _make_tenant(db_session, "av73a")
    tenant_b = await _make_tenant(db_session, "av73b")

    coord_a = await _make_usuario(db_session, tenant_a.id)
    lector_b = await _make_usuario(db_session, tenant_b.id)
    await _grant_permission(db_session, tenant_a.id, coord_a.id, "avisos:publicar")

    app = _make_app(test_engine)
    token_a = _token(coord_a.id, tenant_a.id)
    token_b = _token(lector_b.id, tenant_b.id)

    # Crear aviso en tenant A
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {token_a}"},
            json=_aviso_payload(titulo="Aviso Tenant A"),
        )
    assert resp.status_code == 201, resp.text

    # Feed de usuario del tenant B
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        feed_resp = await client.get(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    assert feed_resp.status_code == 200
    feed = feed_resp.json()
    assert not any(a["titulo"] == "Aviso Tenant A" for a in feed)


# ---------------------------------------------------------------------------
# Task 7.4 — POST /{id}/ack idempotente
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ack_200_idempotente(db_session, test_engine):
    """POST /{id}/ack dos veces retorna 200 ambas; un solo registro en BD."""
    tenant = await _make_tenant(db_session, "av74")
    coord = await _make_usuario(db_session, tenant.id)
    lector = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coord.id, "avisos:publicar")

    app = _make_app(test_engine)
    coord_token = _token(coord.id, tenant.id)
    lector_token = _token(lector.id, tenant.id)

    # Crear aviso con requiere_ack
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {coord_token}"},
            json=_aviso_payload(titulo="Con Ack", requiere_ack=True),
        )
    assert resp.status_code == 201
    aviso_id = resp.json()["id"]

    # Primer ack
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post(
            f"/api/v1/avisos/{aviso_id}/ack",
            headers={"Authorization": f"Bearer {lector_token}"},
        )
    assert r1.status_code == 200, r1.text

    # Segundo ack (idempotente)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r2 = await client.post(
            f"/api/v1/avisos/{aviso_id}/ack",
            headers={"Authorization": f"Bearer {lector_token}"},
        )
    assert r2.status_code == 200, r2.text

    # Verificar un solo registro en BD
    from sqlalchemy import select
    from app.models.aviso import AcknowledgmentAviso
    from sqlalchemy.ext.asyncio import async_sessionmaker as sm

    factory = sm(bind=test_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as verify_session:
        stmt = select(AcknowledgmentAviso).where(
            AcknowledgmentAviso.aviso_id == uuid.UUID(aviso_id),
            AcknowledgmentAviso.usuario_id == lector.id,
        )
        result = await verify_session.execute(stmt)
        acks = result.scalars().all()
    assert len(acks) == 1


# ---------------------------------------------------------------------------
# Task 7.5 — POST /{id}/ack con aviso de otro tenant → 404
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ack_404_aviso_otro_tenant(db_session, test_engine):
    """POST /{id}/ack sobre aviso de otro tenant retorna 404."""
    tenant_a = await _make_tenant(db_session, "av75a")
    tenant_b = await _make_tenant(db_session, "av75b")

    coord_a = await _make_usuario(db_session, tenant_a.id)
    lector_b = await _make_usuario(db_session, tenant_b.id)
    await _grant_permission(db_session, tenant_a.id, coord_a.id, "avisos:publicar")

    app = _make_app(test_engine)
    token_a = _token(coord_a.id, tenant_a.id)
    token_b = _token(lector_b.id, tenant_b.id)

    # Crear aviso en tenant A con requiere_ack
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {token_a}"},
            json=_aviso_payload(titulo="Aviso A", requiere_ack=True),
        )
    assert resp.status_code == 201
    aviso_id = resp.json()["id"]

    # Usuario B intenta hacer ack en aviso de A
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            f"/api/v1/avisos/{aviso_id}/ack",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    assert r.status_code == 404, r.text


# ---------------------------------------------------------------------------
# Task 7.6 — DELETE /{id} → soft delete → no aparece en feed
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_soft_delete_aviso_no_aparece_en_feed(db_session, test_engine):
    """DELETE /{id} y luego GET / no incluye el aviso."""
    tenant = await _make_tenant(db_session, "av76")
    coord = await _make_usuario(db_session, tenant.id)
    lector = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coord.id, "avisos:publicar")

    app = _make_app(test_engine)
    coord_token = _token(coord.id, tenant.id)
    lector_token = _token(lector.id, tenant.id)

    # Crear aviso
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {coord_token}"},
            json=_aviso_payload(titulo="Para Borrar"),
        )
    assert resp.status_code == 201
    aviso_id = resp.json()["id"]

    # Soft delete
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        del_resp = await client.delete(
            f"/api/v1/avisos/{aviso_id}",
            headers={"Authorization": f"Bearer {coord_token}"},
        )
    assert del_resp.status_code == 204, del_resp.text

    # Feed no debe incluirlo
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        feed_resp = await client.get(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {lector_token}"},
        )
    assert feed_resp.status_code == 200
    feed = feed_resp.json()
    assert not any(a["titulo"] == "Para Borrar" for a in feed)


# ---------------------------------------------------------------------------
# Task 7.7 — GET /{id}/acks RBAC y contadores correctos
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_contadores_403_sin_permiso(db_session, test_engine):
    """GET /{id}/acks sin permiso avisos:publicar → 403."""
    tenant = await _make_tenant(db_session, "av77a")
    coord = await _make_usuario(db_session, tenant.id)
    lector = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coord.id, "avisos:publicar")

    app = _make_app(test_engine)
    coord_token = _token(coord.id, tenant.id)
    lector_token = _token(lector.id, tenant.id)

    # Crear aviso
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {coord_token}"},
            json=_aviso_payload(titulo="Para Contadores"),
        )
    aviso_id = resp.json()["id"]

    # Sin permiso → 403
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get(
            f"/api/v1/avisos/{aviso_id}/acks",
            headers={"Authorization": f"Bearer {lector_token}"},
        )
    assert r.status_code == 403, r.text


@pytest.mark.asyncio
async def test_contadores_200_con_valores_correctos(db_session, test_engine):
    """GET /{id}/acks con permiso retorna contadores correctos."""
    tenant = await _make_tenant(db_session, "av77b")
    coord = await _make_usuario(db_session, tenant.id)
    lector1 = await _make_usuario(db_session, tenant.id)
    lector2 = await _make_usuario(db_session, tenant.id)
    await _grant_permission(db_session, tenant.id, coord.id, "avisos:publicar")

    app = _make_app(test_engine)
    coord_token = _token(coord.id, tenant.id)
    lector1_token = _token(lector1.id, tenant.id)
    lector2_token = _token(lector2.id, tenant.id)

    # Crear aviso con requiere_ack
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/avisos/",
            headers={"Authorization": f"Bearer {coord_token}"},
            json=_aviso_payload(titulo="Para Contar Acks", requiere_ack=True),
        )
    assert resp.status_code == 201
    aviso_id = resp.json()["id"]

    # Contadores iniciales → 0
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get(
            f"/api/v1/avisos/{aviso_id}/acks",
            headers={"Authorization": f"Bearer {coord_token}"},
        )
    assert r.status_code == 200
    assert r.json()["total_confirmados"] == 0

    # Lector 1 hace ack
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            f"/api/v1/avisos/{aviso_id}/ack",
            headers={"Authorization": f"Bearer {lector1_token}"},
        )

    # Lector 2 hace ack
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(
            f"/api/v1/avisos/{aviso_id}/ack",
            headers={"Authorization": f"Bearer {lector2_token}"},
        )

    # Contadores → 2
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get(
            f"/api/v1/avisos/{aviso_id}/acks",
            headers={"Authorization": f"Bearer {coord_token}"},
        )
    assert r.status_code == 200
    assert r.json()["total_confirmados"] == 2
