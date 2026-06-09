"""
tests/test_umbral_service.py — TDD tests para UmbralService (C-10, Task 9.3).

Strict TDD:
  RED:  get_or_default sin umbral retorna defaults
  GREEN: implementar
  TRIANGULATE:
    - get_or_default con umbral retorna el persistido
    - crear umbral persiste correctamente
    - actualizar umbral
"""
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(autouse=True)
async def all_tables(test_engine):
    from app.core.database import Base
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.drop_all(c, checkfirst=True))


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
async def ctx(db_session):
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.asignacion import Asignacion
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado
    from app.models.rol import Rol
    from app.models.tenant import Tenant, TenantEstado
    from app.models.usuario import Usuario

    t = Tenant(slug=f"us-{uuid.uuid4().hex[:8]}", nombre="US Test", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.flush()

    mat = Materia(tenant_id=t.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Mat", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=t.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Car", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(tenant_id=t.id, carrera_id=carr.id, nombre=f"K{uuid.uuid4().hex[:4]}", anio=2025, vig_desde=date.today(), estado=CohorteEstado.activa)
    db_session.add(coh)
    await db_session.flush()

    email = f"actor-{uuid.uuid4().hex[:8]}@t.com"
    actor = Usuario(email=email, email_lookup_hash=compute_email_lookup_hash(email), password_hash=hash_password("P!"), tenant_id=t.id)
    db_session.add(actor)
    await db_session.flush()

    rol = Rol(tenant_id=t.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(rol)
    await db_session.flush()

    asig = Asignacion(tenant_id=t.id, usuario_id=actor.id, rol_id=rol.id, desde=date.today())
    db_session.add(asig)
    await db_session.commit()

    return {"tenant": t, "mat": mat, "asig": asig}


class TestUmbralService:

    @pytest.mark.asyncio
    async def test_get_or_default_sin_umbral_retorna_defaults(self, db_session, ctx):
        """RED → GREEN: sin UmbralMateria → defaults (60, valores por defecto)."""
        from app.services.umbral_service import UmbralService

        service = UmbralService(db_session, ctx["tenant"].id)
        umbral = await service.get_or_default(ctx["asig"].id)

        assert umbral.umbral_pct == 60
        assert "Satisfactorio" in umbral.valores_aprobatorios
        assert umbral.id is None

    @pytest.mark.asyncio
    async def test_get_or_default_con_umbral_retorna_persistido(self, db_session, ctx):
        """TRIANGULATE: con UmbralMateria persistido → retorna ese registro."""
        from app.models.umbral_materia import UmbralMateria
        from app.services.umbral_service import UmbralService

        u = UmbralMateria(
            tenant_id=ctx["tenant"].id,
            asignacion_id=ctx["asig"].id,
            materia_id=ctx["mat"].id,
            umbral_pct=75,
            valores_aprobatorios=["Excelente"],
        )
        db_session.add(u)
        await db_session.commit()

        service = UmbralService(db_session, ctx["tenant"].id)
        umbral = await service.get_or_default(ctx["asig"].id)

        assert umbral.umbral_pct == 75
        assert umbral.valores_aprobatorios == ["Excelente"]
        assert umbral.id is not None

    @pytest.mark.asyncio
    async def test_crear_umbral_persiste(self, db_session, ctx):
        """TRIANGULATE: crear umbral lo guarda en DB."""
        from app.services.umbral_service import UmbralService

        service = UmbralService(db_session, ctx["tenant"].id)
        umbral = await service.crear(
            asignacion_id=ctx["asig"].id,
            materia_id=ctx["mat"].id,
            umbral_pct=70,
            valores_aprobatorios=["Bien", "Muy bien"],
        )
        await db_session.commit()

        assert umbral.id is not None
        assert umbral.umbral_pct == 70

    @pytest.mark.asyncio
    async def test_actualizar_umbral(self, db_session, ctx):
        """TRIANGULATE: actualizar umbral cambia los campos."""
        from app.models.umbral_materia import UmbralMateria
        from app.services.umbral_service import UmbralService

        u = UmbralMateria(
            tenant_id=ctx["tenant"].id,
            asignacion_id=ctx["asig"].id,
            materia_id=ctx["mat"].id,
            umbral_pct=60,
            valores_aprobatorios=["Satisfactorio"],
        )
        db_session.add(u)
        await db_session.commit()

        service = UmbralService(db_session, ctx["tenant"].id)
        updated = await service.actualizar(u.id, umbral_pct=85, valores_aprobatorios=["Destacado"])
        await db_session.commit()

        assert updated.umbral_pct == 85
        assert updated.valores_aprobatorios == ["Destacado"]
