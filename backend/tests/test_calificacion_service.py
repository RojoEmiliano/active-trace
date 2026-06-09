"""
tests/test_calificacion_service.py — TDD tests para CalificacionService y _derive_aprobado (C-10, Task 9.2).

Strict TDD:
  RED:  _derive_aprobado numérica >= umbral → True
  GREEN: implementar
  TRIANGULATE:
    - _derive_aprobado numérica < umbral → False
    - _derive_aprobado textual en conjunto → True
    - _derive_aprobado textual fuera → False
    - cargar crea N Calificacion
    - sin umbral usa defaults (umbral_pct=60)
"""
import csv
import io
import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helper de derivación (tests unitarios puros)
# ---------------------------------------------------------------------------


class TestDeriveAprobado:

    def test_numerica_mayor_igual_umbral_es_aprobado(self):
        """RED → GREEN."""
        from app.services.calificacion_service import _derive_aprobado
        assert _derive_aprobado(75.0, None, 60, []) is True

    def test_numerica_menor_umbral_no_aprobado(self):
        """TRIANGULATE."""
        from app.services.calificacion_service import _derive_aprobado
        assert _derive_aprobado(45.0, None, 60, []) is False

    def test_numerica_igual_umbral_es_aprobado(self):
        """TRIANGULATE: borde exacto."""
        from app.services.calificacion_service import _derive_aprobado
        assert _derive_aprobado(60.0, None, 60, []) is True

    def test_textual_en_conjunto_aprobatorio(self):
        """TRIANGULATE."""
        from app.services.calificacion_service import _derive_aprobado
        valores = ["Satisfactorio", "Supera lo esperado"]
        assert _derive_aprobado(None, "Satisfactorio", 60, valores) is True

    def test_textual_fuera_del_conjunto(self):
        """TRIANGULATE."""
        from app.services.calificacion_service import _derive_aprobado
        valores = ["Satisfactorio", "Supera lo esperado"]
        assert _derive_aprobado(None, "No entregado", 60, valores) is False

    def test_sin_nota_no_aprobado(self):
        """TRIANGULATE: sin nota numérica ni textual → False."""
        from app.services.calificacion_service import _derive_aprobado
        assert _derive_aprobado(None, None, 60, []) is False


# ---------------------------------------------------------------------------
# Fixtures DB
# ---------------------------------------------------------------------------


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

    t = Tenant(slug=f"cs-{uuid.uuid4().hex[:8]}", nombre="CS Test", estado=TenantEstado.activo)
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

    return {"tenant": t, "mat": mat, "asig": asig, "actor": actor}


def _csv_bytes(rows):
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return buf.getvalue().encode("utf-8")


SAMPLE_ROWS = [
    {"nombre": "Ana", "email": "ana@x.com", "TP1": "80", "TP2": "55"},
    {"nombre": "Luis", "email": "luis@x.com", "TP1": "70", "TP2": "90"},
]


class TestCalificacionService:

    @pytest.mark.asyncio
    async def test_cargar_crea_n_calificaciones(self, db_session, ctx):
        """RED → GREEN: cargar crea Calificacion por alumno×actividad."""
        from app.repositories.calificacion_repo import CalificacionRepository
        from app.services.calificacion_service import CalificacionService

        service = CalificacionService(db_session, ctx["tenant"].id)
        data = _csv_bytes(SAMPLE_ROWS)

        count = await service.cargar(
            materia_id=ctx["mat"].id,
            asignacion_id=ctx["asig"].id,
            file_bytes=data,
            filename="notas.csv",
            actividades_seleccionadas=["TP1", "TP2"],
            actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        assert count == 4  # 2 alumnos × 2 actividades

        repo = CalificacionRepository(db_session, ctx["tenant"].id)
        cals = await repo.list_by_materia_asignacion(ctx["mat"].id, ctx["asig"].id)
        assert len(cals) == 4

    @pytest.mark.asyncio
    async def test_cargar_sin_umbral_usa_defaults_60(self, db_session, ctx):
        """TRIANGULATE: sin UmbralMateria configurado, umbral_pct=60 por defecto."""
        from app.repositories.calificacion_repo import CalificacionRepository
        from app.services.calificacion_service import CalificacionService

        rows = [{"nombre": "Ana", "email": "ana@x.com", "TP1": "70"}]  # 70 >= 60 → aprobado
        service = CalificacionService(db_session, ctx["tenant"].id)
        await service.cargar(
            materia_id=ctx["mat"].id,
            asignacion_id=ctx["asig"].id,
            file_bytes=_csv_bytes(rows),
            filename="n.csv",
            actividades_seleccionadas=["TP1"],
            actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        repo = CalificacionRepository(db_session, ctx["tenant"].id)
        cals = await repo.list_by_materia_asignacion(ctx["mat"].id, ctx["asig"].id)
        assert cals[0].aprobado is True

    @pytest.mark.asyncio
    async def test_cargar_con_umbral_personalizado(self, db_session, ctx):
        """TRIANGULATE: con UmbralMateria umbral_pct=80, nota=70 → no aprobado."""
        from app.models.umbral_materia import UmbralMateria
        from app.repositories.calificacion_repo import CalificacionRepository
        from app.services.calificacion_service import CalificacionService

        # Crear umbral con pct=80
        umbral = UmbralMateria(
            tenant_id=ctx["tenant"].id,
            asignacion_id=ctx["asig"].id,
            materia_id=ctx["mat"].id,
            umbral_pct=80,
            valores_aprobatorios=[],
        )
        db_session.add(umbral)
        await db_session.commit()

        rows = [{"nombre": "Ana", "email": "ana@x.com", "TP1": "70"}]  # 70 < 80 → no aprobado
        service = CalificacionService(db_session, ctx["tenant"].id)
        await service.cargar(
            materia_id=ctx["mat"].id,
            asignacion_id=ctx["asig"].id,
            file_bytes=_csv_bytes(rows),
            filename="n.csv",
            actividades_seleccionadas=["TP1"],
            actor_id=ctx["actor"].id,
        )
        await db_session.commit()

        repo = CalificacionRepository(db_session, ctx["tenant"].id)
        cals = await repo.list_by_materia_asignacion(ctx["mat"].id, ctx["asig"].id)
        assert cals[0].aprobado is False
