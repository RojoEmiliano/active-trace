"""
tests/test_inbox.py — TDD tests para el módulo de bandeja de mensajes interna (C-20).

Strict TDD:
  Task 10.1 RED   — test_get_inbox_200_lista_vacia
  Task 10.2 GREEN — implementar GET /api/v1/inbox mínimo (ya implementado)
  Task 10.3 TRIANGULATE — test_post_inbox_201_crea_hilo
  Task 10.4 — test_get_inbox_lista_el_hilo_creado
  Task 10.5 — test_post_hilo_mensajes_201_agrega_mensaje
  Task 10.6 — test_patch_mensajes_leer_200_idempotente
  Task 10.7 — test_no_participante_no_puede_responder_403
  Task 10.8 — test_hilo_cerrado_rechaza_mensajes_422
  Task 10.9 — test_tenant_isolation_usuario_no_ve_hilos_otro_tenant
  Task 10.10 REFACTOR — helpers extraídos en funciones de módulo
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# _drop_all_clean — patrón de limpieza de ENUM (igual que otros tests)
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
# Task 10.10 — Helpers extraídos (REFACTOR)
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


async def _make_tenant(session, slug_prefix: str = "inbox") -> object:
    from app.models.tenant import Tenant, TenantEstado
    t = Tenant(
        slug=f"{slug_prefix}-{uuid.uuid4().hex[:8]}",
        nombre=f"Test Inbox Tenant {slug_prefix}",
        estado=TenantEstado.activo,
    )
    session.add(t)
    await session.commit()
    return t


async def _make_usuario(session, tenant_id, nombre: str = "Test", apellidos: str = "User"):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.usuario import Usuario
    email = f"u-{uuid.uuid4().hex[:8]}@t.com"
    u = Usuario(
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P@ss!"),
        tenant_id=tenant_id,
        nombre=nombre,
        apellidos=apellidos,
    )
    session.add(u)
    await session.commit()
    return u


async def _crear_hilo_via_api(
    client: AsyncClient,
    token: str,
    asunto: str,
    cuerpo: str,
    destinatarios: list[uuid.UUID],
) -> dict:
    """Helper que crea un hilo via POST /api/v1/inbox y retorna el JSON."""
    resp = await client.post(
        "/api/v1/inbox",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "asunto": asunto,
            "cuerpo": cuerpo,
            "destinatarios": [str(d) for d in destinatarios],
        },
    )
    return resp


# ---------------------------------------------------------------------------
# Task 10.1 RED → 10.2 GREEN — GET /api/v1/inbox retorna 200 lista vacía
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_inbox_200_lista_vacia(db_session, test_engine):
    """GET /api/v1/inbox retorna 200 con lista vacía para usuario sin hilos."""
    tenant = await _make_tenant(db_session, "a")
    usuario = await _make_usuario(db_session, tenant.id)

    app = _make_app(test_engine)
    token = _token(usuario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/inbox",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data == []


# ---------------------------------------------------------------------------
# Task 10.3 TRIANGULATE — POST /api/v1/inbox crea hilo → 201
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_post_inbox_201_crea_hilo(db_session, test_engine):
    """POST /api/v1/inbox con asunto, cuerpo y destinatarios → 201 con datos del hilo."""
    tenant = await _make_tenant(db_session, "b")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "Uno")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "Dos")

    app = _make_app(test_engine)
    token = _token(creador.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await _crear_hilo_via_api(
            client, token,
            asunto="Consulta sobre el parcial",
            cuerpo="Hola, ¿cuándo es el examen?",
            destinatarios=[destinatario.id],
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["asunto"] == "Consulta sobre el parcial"
    assert data["cerrado"] is False
    assert str(creador.id) == data["creado_por"]
    assert len(data["mensajes"]) == 1
    assert data["mensajes"][0]["cuerpo"] == "Hola, ¿cuándo es el examen?"


# ---------------------------------------------------------------------------
# Task 10.4 — GET /api/v1/inbox lista el hilo creado
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_inbox_lista_el_hilo_creado(db_session, test_engine):
    """GET /api/v1/inbox lista el hilo recién creado para el creador."""
    tenant = await _make_tenant(db_session, "c")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "Lista")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "Lista")

    app = _make_app(test_engine)
    token = _token(creador.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo
        create_resp = await _crear_hilo_via_api(
            client, token,
            asunto="Asunto visible",
            cuerpo="Primer mensaje",
            destinatarios=[destinatario.id],
        )
        assert create_resp.status_code == 201, create_resp.text

        # Verificar que aparece en la lista
        list_resp = await client.get(
            "/api/v1/inbox",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert list_resp.status_code == 200, list_resp.text
    data = list_resp.json()
    assert len(data) == 1
    assert data[0]["asunto"] == "Asunto visible"


@pytest.mark.asyncio
async def test_get_inbox_lista_para_destinatario_tambien(db_session, test_engine):
    """GET /api/v1/inbox también lista el hilo para el destinatario (participante)."""
    tenant = await _make_tenant(db_session, "d")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "Part")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "Part")

    app = _make_app(test_engine)
    token_creador = _token(creador.id, tenant.id)
    token_dest = _token(destinatario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        create_resp = await _crear_hilo_via_api(
            client, token_creador,
            asunto="Hilo compartido",
            cuerpo="Texto",
            destinatarios=[destinatario.id],
        )
        assert create_resp.status_code == 201, create_resp.text

        # El destinatario también puede ver el hilo
        list_resp = await client.get(
            "/api/v1/inbox",
            headers={"Authorization": f"Bearer {token_dest}"},
        )

    assert list_resp.status_code == 200, list_resp.text
    data = list_resp.json()
    assert len(data) == 1
    assert data[0]["asunto"] == "Hilo compartido"


# ---------------------------------------------------------------------------
# Task 10.5 — POST /api/v1/inbox/{hilo_id}/mensajes agrega mensaje → 201
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_post_hilo_mensajes_201_agrega_mensaje(db_session, test_engine):
    """POST /api/v1/inbox/{hilo_id}/mensajes agrega mensaje al hilo → 201."""
    tenant = await _make_tenant(db_session, "e")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "Resp")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "Resp")

    app = _make_app(test_engine)
    token_creador = _token(creador.id, tenant.id)
    token_dest = _token(destinatario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo
        create_resp = await _crear_hilo_via_api(
            client, token_creador,
            asunto="Pregunta",
            cuerpo="Mensaje inicial",
            destinatarios=[destinatario.id],
        )
        assert create_resp.status_code == 201, create_resp.text
        hilo_id = create_resp.json()["id"]

        # Destinatario responde
        resp = await client.post(
            f"/api/v1/inbox/{hilo_id}/mensajes",
            headers={"Authorization": f"Bearer {token_dest}"},
            json={"cuerpo": "Respuesta del destinatario"},
        )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["cuerpo"] == "Respuesta del destinatario"
    assert data["hilo_id"] == hilo_id
    assert str(destinatario.id) == data["autor_id"]
    assert data["leido_at"] is None


# ---------------------------------------------------------------------------
# Task 10.6 — PATCH .../leer marca leído → 200 (idempotente)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_patch_mensajes_leer_200_idempotente(db_session, test_engine):
    """PATCH /api/v1/inbox/{hilo_id}/mensajes/{id}/leer marca leído → 200.
    Segunda llamada es idempotente (leido_at no cambia).
    """
    tenant = await _make_tenant(db_session, "f")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "Leer")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "Leer")

    app = _make_app(test_engine)
    token_creador = _token(creador.id, tenant.id)
    token_dest = _token(destinatario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo
        create_resp = await _crear_hilo_via_api(
            client, token_creador,
            asunto="Lectura",
            cuerpo="Texto a leer",
            destinatarios=[destinatario.id],
        )
        assert create_resp.status_code == 201, create_resp.text
        hilo_data = create_resp.json()
        hilo_id = hilo_data["id"]
        mensaje_id = hilo_data["mensajes"][0]["id"]

        # Marcar como leído (primera vez)
        resp1 = await client.patch(
            f"/api/v1/inbox/{hilo_id}/mensajes/{mensaje_id}/leer",
            headers={"Authorization": f"Bearer {token_dest}"},
        )
        assert resp1.status_code == 200, resp1.text
        data1 = resp1.json()
        assert data1["leido_at"] is not None

        # Segunda llamada — idempotente, leido_at no debe cambiar
        resp2 = await client.patch(
            f"/api/v1/inbox/{hilo_id}/mensajes/{mensaje_id}/leer",
            headers={"Authorization": f"Bearer {token_dest}"},
        )
        assert resp2.status_code == 200, resp2.text
        data2 = resp2.json()
        assert data2["leido_at"] == data1["leido_at"]


# ---------------------------------------------------------------------------
# Task 10.7 — No participante intenta responder → 403
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_no_participante_no_puede_responder_403(db_session, test_engine):
    """POST /api/v1/inbox/{hilo_id}/mensajes por no-participante → 403."""
    tenant = await _make_tenant(db_session, "g")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "403")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "403")
    intruso = await _make_usuario(db_session, tenant.id, "Intruso", "403")

    app = _make_app(test_engine)
    token_creador = _token(creador.id, tenant.id)
    token_intruso = _token(intruso.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo entre creador y destinatario (sin intruso)
        create_resp = await _crear_hilo_via_api(
            client, token_creador,
            asunto="Privado",
            cuerpo="Solo entre nosotros",
            destinatarios=[destinatario.id],
        )
        assert create_resp.status_code == 201, create_resp.text
        hilo_id = create_resp.json()["id"]

        # Intruso intenta responder → 403
        resp = await client.post(
            f"/api/v1/inbox/{hilo_id}/mensajes",
            headers={"Authorization": f"Bearer {token_intruso}"},
            json={"cuerpo": "Me meto donde no debo"},
        )

    assert resp.status_code == 403, resp.text


# ---------------------------------------------------------------------------
# Task 10.8 — Hilo cerrado rechaza mensajes → 422
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_hilo_cerrado_rechaza_mensajes_422(db_session, test_engine):
    """POST /api/v1/inbox/{hilo_id}/mensajes en hilo cerrado → 422."""
    from sqlalchemy import select
    from app.models.mensajeria import HiloMensaje

    tenant = await _make_tenant(db_session, "h")
    creador = await _make_usuario(db_session, tenant.id, "Creador", "Cerrado")
    destinatario = await _make_usuario(db_session, tenant.id, "Dest", "Cerrado")

    app = _make_app(test_engine)
    token_creador = _token(creador.id, tenant.id)
    token_dest = _token(destinatario.id, tenant.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo
        create_resp = await _crear_hilo_via_api(
            client, token_creador,
            asunto="Hilo a cerrar",
            cuerpo="Mensaje inicial",
            destinatarios=[destinatario.id],
        )
        assert create_resp.status_code == 201, create_resp.text
        hilo_id = uuid.UUID(create_resp.json()["id"])

    # Cerrar el hilo directamente en la DB
    async with async_sessionmaker(
        bind=test_engine, class_=AsyncSession,
        expire_on_commit=False, autoflush=False,
    )() as session:
        stmt = select(HiloMensaje).where(HiloMensaje.id == hilo_id)
        result = await session.execute(stmt)
        hilo = result.scalar_one()
        hilo.cerrado = True
        session.add(hilo)
        await session.commit()

    # Intentar responder en hilo cerrado → 422
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            f"/api/v1/inbox/{hilo_id}/mensajes",
            headers={"Authorization": f"Bearer {token_dest}"},
            json={"cuerpo": "No debería poder enviar esto"},
        )

    assert resp.status_code == 422, resp.text


# ---------------------------------------------------------------------------
# Task 10.9 — Tenant isolation: usuario A no ve hilos de tenant B
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_tenant_isolation_usuario_no_ve_hilos_otro_tenant(db_session, test_engine):
    """Tenant isolation: usuario de tenant B no ve hilos de tenant A."""
    tenant_a = await _make_tenant(db_session, "ti-a")
    tenant_b = await _make_tenant(db_session, "ti-b")

    usuario_a1 = await _make_usuario(db_session, tenant_a.id, "A1", "TenantA")
    usuario_a2 = await _make_usuario(db_session, tenant_a.id, "A2", "TenantA")
    usuario_b = await _make_usuario(db_session, tenant_b.id, "B1", "TenantB")

    app = _make_app(test_engine)
    token_a1 = _token(usuario_a1.id, tenant_a.id)
    token_b = _token(usuario_b.id, tenant_b.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo en tenant A
        create_resp = await _crear_hilo_via_api(
            client, token_a1,
            asunto="Hilo privado tenant A",
            cuerpo="Contenido de tenant A",
            destinatarios=[usuario_a2.id],
        )
        assert create_resp.status_code == 201, create_resp.text

        # Usuario de tenant B consulta su inbox → debe estar vacío
        list_resp_b = await client.get(
            "/api/v1/inbox",
            headers={"Authorization": f"Bearer {token_b}"},
        )

    assert list_resp_b.status_code == 200, list_resp_b.text
    data_b = list_resp_b.json()
    assert data_b == [], f"Tenant B no debería ver hilos de Tenant A, pero vio: {data_b}"


@pytest.mark.asyncio
async def test_tenant_isolation_no_participante_otro_tenant_no_puede_responder(
    db_session, test_engine
):
    """Usuario de tenant B no puede responder en hilo de tenant A → 403."""
    tenant_a = await _make_tenant(db_session, "ti2-a")
    tenant_b = await _make_tenant(db_session, "ti2-b")

    usuario_a1 = await _make_usuario(db_session, tenant_a.id, "A1", "Iso")
    usuario_a2 = await _make_usuario(db_session, tenant_a.id, "A2", "Iso")
    usuario_b = await _make_usuario(db_session, tenant_b.id, "B1", "Iso")

    app = _make_app(test_engine)
    token_a1 = _token(usuario_a1.id, tenant_a.id)
    token_b = _token(usuario_b.id, tenant_b.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Crear hilo en tenant A
        create_resp = await _crear_hilo_via_api(
            client, token_a1,
            asunto="Hilo A",
            cuerpo="Solo A",
            destinatarios=[usuario_a2.id],
        )
        assert create_resp.status_code == 201, create_resp.text
        hilo_id = create_resp.json()["id"]

        # Usuario B intenta responder en hilo de A → 403
        resp = await client.post(
            f"/api/v1/inbox/{hilo_id}/mensajes",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"cuerpo": "Intruso cross-tenant"},
        )

    assert resp.status_code == 403, resp.text
