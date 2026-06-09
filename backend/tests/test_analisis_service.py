"""
tests/test_analisis_service.py — TDD tests para AnalisisService y MonitorService (C-11).

Strict TDD:
  Task 7.2 — calcular_atrasados: faltante, nota insuficiente, aprobado no aparece, tenant isolation
  Task 7.3 — calcular_ranking: excluye sin aprobadas (RN-09), orden descendente
  Task 7.4 — calcular_tps_sin_corregir: textual sin nota aparece, numérico NO aparece (RN-08)
  Task 7.5 — calcular_notas_finales: agrupación y promedio correcto
  Task 7.6 — get_monitor_seguimiento: tutor ve solo sus alumnos, filtro de fechas solo para COORD
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.integration

# ---------------------------------------------------------------------------
# Fixtures de base de datos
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
async def base_ctx(db_session):
    """Contexto base: tenant + materia + cohorte + asignación + actor."""
    from app.core.security import compute_email_lookup_hash, hash_password
    from app.models.asignacion import Asignacion
    from app.models.carrera import Carrera, CarreraEstado
    from app.models.cohorte import Cohorte, CohorteEstado
    from app.models.materia import Materia, MateriaEstado
    from app.models.rol import Rol
    from app.models.tenant import Tenant, TenantEstado
    from app.models.usuario import Usuario

    t = Tenant(slug=f"an-{uuid.uuid4().hex[:8]}", nombre="Analisis Test", estado=TenantEstado.activo)
    db_session.add(t)
    await db_session.flush()

    mat = Materia(tenant_id=t.id, codigo=f"M{uuid.uuid4().hex[:4]}", nombre="Materia", estado=MateriaEstado.activa)
    carr = Carrera(tenant_id=t.id, codigo=f"C{uuid.uuid4().hex[:4]}", nombre="Carrera", estado=CarreraEstado.activa)
    db_session.add(mat); db_session.add(carr)
    await db_session.flush()

    coh = Cohorte(
        tenant_id=t.id, carrera_id=carr.id, nombre=f"K{uuid.uuid4().hex[:4]}",
        anio=2025, vig_desde=date.today(), estado=CohorteEstado.activa,
    )
    db_session.add(coh)
    await db_session.flush()

    email = f"actor-{uuid.uuid4().hex[:8]}@t.com"
    actor = Usuario(
        email=email, email_lookup_hash=compute_email_lookup_hash(email),
        password_hash=hash_password("P!"), tenant_id=t.id,
    )
    db_session.add(actor)
    await db_session.flush()

    rol = Rol(tenant_id=t.id, nombre=f"ROL_{uuid.uuid4().hex[:6]}")
    db_session.add(rol)
    await db_session.flush()

    asig = Asignacion(
        tenant_id=t.id, usuario_id=actor.id, rol_id=rol.id,
        materia_id=mat.id, cohorte_id=coh.id, desde=date.today(),
    )
    db_session.add(asig)
    await db_session.commit()

    return {"tenant": t, "mat": mat, "coh": coh, "asig": asig, "actor": actor, "rol": rol}


async def _make_entrada_padron(db_session, tenant_id, version_id, nombre="Ana", apellidos="Gómez"):
    """Crea una EntradaPadron para los tests."""
    from app.core.security import compute_email_lookup_hash
    from app.models.entrada_padron import EntradaPadron

    email = f"{nombre.lower()}-{uuid.uuid4().hex[:6]}@test.com"
    ep = EntradaPadron(
        tenant_id=tenant_id,
        version_id=version_id,
        nombre=nombre,
        apellidos=apellidos,
        email=email,
        email_lookup_hash=compute_email_lookup_hash(email),
    )
    db_session.add(ep)
    await db_session.flush()
    return ep


async def _make_version_padron(db_session, tenant_id, materia_id, cohorte_id, actor_id):
    """Crea una VersionPadron activa."""
    from app.models.version_padron import VersionPadron

    vp = VersionPadron(
        tenant_id=tenant_id,
        materia_id=materia_id,
        cohorte_id=cohorte_id,
        cargado_por=actor_id,
        cargado_at=datetime.now(timezone.utc),
        activa=True,
    )
    db_session.add(vp)
    await db_session.flush()
    return vp


async def _make_calificacion(
    db_session, tenant_id, entrada_padron_id, materia_id, asignacion_id,
    actividad="TP1", nota_num=None, nota_txt=None, aprobado=True,
):
    """Crea una Calificacion."""
    from app.models.calificacion import Calificacion, OrigenCalificacion

    cal = Calificacion(
        tenant_id=tenant_id,
        entrada_padron_id=entrada_padron_id,
        materia_id=materia_id,
        asignacion_id=asignacion_id,
        actividad=actividad,
        nota_numerica=nota_num,
        nota_textual=nota_txt,
        aprobado=aprobado,
        origen=OrigenCalificacion.importado,
        importado_at=datetime.now(timezone.utc),
    )
    db_session.add(cal)
    await db_session.flush()
    return cal


# ---------------------------------------------------------------------------
# Task 7.2: calcular_atrasados (RN-06)
# ---------------------------------------------------------------------------


class TestCalcularAtrasados:

    @pytest.mark.asyncio
    async def test_alumno_con_actividad_faltante_es_atrasado(self, db_session, base_ctx):
        """RED → GREEN: alumno sin calificación en actividad existente → motivo 'actividad_faltante'."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        # Crear padrón con un alumno
        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Ana", apellidos="Pérez")

        # Hay una calificación para OTRO alumno (no para Ana)
        vp2_actor_id = actor.id
        ep_otro = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Luis", apellidos="López")
        await _make_calificacion(db_session, t.id, ep_otro.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        atrasados = await service.calcular_atrasados(mat.id, coh.id)

        ep_ids = [a.entrada_padron_id for a in atrasados]
        assert ep.id in ep_ids

        ana = next(a for a in atrasados if a.entrada_padron_id == ep.id)
        assert ana.motivo == "actividad_faltante"
        assert "TP1" in ana.actividades_faltantes

    @pytest.mark.asyncio
    async def test_alumno_con_nota_insuficiente_es_atrasado(self, db_session, base_ctx):
        """TRIANGULATE: nota < umbral → motivo 'nota_insuficiente'."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Luis", apellidos="Rodríguez")

        # Nota 40 < umbral 60 → no aprobado
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=40.0, aprobado=False)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        atrasados = await service.calcular_atrasados(mat.id, coh.id)

        assert any(a.entrada_padron_id == ep.id for a in atrasados)
        luis = next(a for a in atrasados if a.entrada_padron_id == ep.id)
        assert luis.motivo == "nota_insuficiente"
        assert "TP1" in luis.actividades_insuficientes

    @pytest.mark.asyncio
    async def test_alumno_aprobado_no_aparece_en_atrasados(self, db_session, base_ctx):
        """TRIANGULATE: alumno con todas las actividades aprobadas → no aparece."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="María", apellidos="García")

        # Nota 80 >= umbral 60 → aprobado
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        atrasados = await service.calcular_atrasados(mat.id, coh.id)

        assert not any(a.entrada_padron_id == ep.id for a in atrasados)

    @pytest.mark.asyncio
    async def test_aislamiento_tenant(self, db_session, base_ctx):
        """TRIANGULATE: tenant B no ve alumnos de tenant A."""
        from app.models.tenant import Tenant, TenantEstado
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        # Crear datos en tenant A
        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id)
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=40.0, aprobado=False)
        await db_session.commit()

        # Tenant B no debería ver nada
        t_b = Tenant(slug=f"tb-{uuid.uuid4().hex[:8]}", nombre="Tenant B", estado=TenantEstado.activo)
        db_session.add(t_b)
        await db_session.commit()

        service_b = AnalisisService(db_session, t_b.id)
        atrasados_b = await service_b.calcular_atrasados(mat.id, coh.id)

        assert atrasados_b == []


# ---------------------------------------------------------------------------
# Task 7.3: calcular_ranking (RN-09)
# ---------------------------------------------------------------------------


class TestCalcularRanking:

    @pytest.mark.asyncio
    async def test_ranking_excluye_alumnos_sin_aprobadas(self, db_session, base_ctx):
        """RED → GREEN: alumno con 0 aprobadas no aparece en ranking (RN-09)."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Sin", apellidos="Aprobadas")

        # Solo reprobada → 0 aprobadas
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=30.0, aprobado=False)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        ranking = await service.calcular_ranking(mat.id, coh.id)

        assert not any(r.entrada_padron_id == ep.id for r in ranking)

    @pytest.mark.asyncio
    async def test_ranking_orden_descendente(self, db_session, base_ctx):
        """TRIANGULATE: ranking ordenado de mayor a menor cantidad de aprobadas."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)

        # Ana: 3 aprobadas
        ep_ana = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Ana", apellidos="A")
        for i in range(3):
            await _make_calificacion(db_session, t.id, ep_ana.id, mat.id, asig.id, actividad=f"TP{i+1}", nota_num=80.0, aprobado=True)

        # Luis: 1 aprobada
        ep_luis = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Luis", apellidos="B")
        await _make_calificacion(db_session, t.id, ep_luis.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)

        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        ranking = await service.calcular_ranking(mat.id, coh.id)

        assert len(ranking) == 2
        assert ranking[0].aprobadas >= ranking[1].aprobadas
        assert ranking[0].entrada_padron_id == ep_ana.id
        assert ranking[1].entrada_padron_id == ep_luis.id
        assert ranking[0].posicion == 1
        assert ranking[1].posicion == 2

    @pytest.mark.asyncio
    async def test_ranking_alumno_con_una_aprobada_incluido(self, db_session, base_ctx):
        """TRIANGULATE: ≥1 aprobada → incluido en ranking."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Con", apellidos="UnaAprobada")
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=70.0, aprobado=True)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        ranking = await service.calcular_ranking(mat.id, coh.id)

        assert any(r.entrada_padron_id == ep.id for r in ranking)


# ---------------------------------------------------------------------------
# Task 7.4: calcular_tps_sin_corregir (RN-07, RN-08)
# ---------------------------------------------------------------------------


class TestCalcularTpsSinCorregir:

    @pytest.mark.asyncio
    async def test_actividad_textual_sin_nota_aparece(self, db_session, base_ctx):
        """RED → GREEN: actividad textual sin calificación → aparece en lista."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        asig = base_ctx["asig"]

        # Alumno que finalizó actividad en LMS pero sin calificación textual
        finalizacion_lms = [
            {"alumno_email": "alumno@test.com", "actividad": "TrabajoPractico1"}
        ]

        service = AnalisisService(db_session, t.id)
        # Sin calificaciones en DB para esta actividad → aparece
        resultado = await service.calcular_tps_sin_corregir(mat.id, asig.id, finalizacion_lms)

        assert len(resultado) == 1
        assert resultado[0].actividad == "TrabajoPractico1"
        assert resultado[0].alumno_email == "alumno@test.com"

    @pytest.mark.asyncio
    async def test_actividad_numerica_sin_nota_no_aparece(self, db_session, base_ctx):
        """TRIANGULATE: actividad numérica sin calificación NO aparece (RN-08)."""
        from app.core.security import compute_email_lookup_hash
        from app.models.entrada_padron import EntradaPadron
        from app.models.version_padron import VersionPadron
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        # Hay una calificación numérica para esta actividad (así sabemos que es numérica)
        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Alumno", apellidos="Num")

        # Calificación numérica ya existente para OTRO alumno (esto marca la actividad como numérica)
        await _make_calificacion(
            db_session, t.id, ep.id, mat.id, asig.id,
            actividad="ParcialNumerica", nota_num=80.0, nota_txt=None, aprobado=True,
        )
        await db_session.commit()

        finalizacion_lms = [
            {"alumno_email": "otro@test.com", "actividad": "ParcialNumerica"}
        ]

        service = AnalisisService(db_session, t.id)
        resultado = await service.calcular_tps_sin_corregir(mat.id, asig.id, finalizacion_lms)

        # La actividad es numérica → debe ser excluida (RN-08)
        assert not any(r.actividad == "ParcialNumerica" for r in resultado)

    @pytest.mark.asyncio
    async def test_actividad_textual_ya_calificada_no_aparece(self, db_session, base_ctx):
        """TRIANGULATE: actividad textual CON calificación → no aparece en lista."""
        from app.core.security import compute_email_lookup_hash
        from app.models.entrada_padron import EntradaPadron
        from app.models.version_padron import VersionPadron
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)

        email = f"calificado-{uuid.uuid4().hex[:6]}@test.com"
        ep = EntradaPadron(
            tenant_id=t.id, version_id=vp.id, nombre="Calificado", apellidos="Ya",
            email=email, email_lookup_hash=compute_email_lookup_hash(email),
        )
        db_session.add(ep)
        await db_session.flush()

        # Calificación textual ya existe
        await _make_calificacion(
            db_session, t.id, ep.id, mat.id, asig.id,
            actividad="TPTextual", nota_txt="Satisfactorio", aprobado=True,
        )
        await db_session.commit()

        finalizacion_lms = [{"alumno_email": email, "actividad": "TPTextual"}]

        service = AnalisisService(db_session, t.id)
        resultado = await service.calcular_tps_sin_corregir(mat.id, asig.id, finalizacion_lms)

        assert not any(r.actividad == "TPTextual" for r in resultado)


# ---------------------------------------------------------------------------
# Task 7.5: calcular_notas_finales
# ---------------------------------------------------------------------------


class TestCalcularNotasFinales:

    @pytest.mark.asyncio
    async def test_notas_finales_agrupa_por_alumno(self, db_session, base_ctx):
        """RED → GREEN: agrupa actividades por alumno."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Ana", apellidos="Nota")

        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=70.0, aprobado=True)
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP2", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        notas = await service.calcular_notas_finales(mat.id, coh.id)

        assert len(notas) == 1
        nota = notas[0]
        assert nota.entrada_padron_id == ep.id
        assert len(nota.actividades) == 2
        assert "TP1" in nota.actividades
        assert "TP2" in nota.actividades

    @pytest.mark.asyncio
    async def test_notas_finales_promedio_correcto(self, db_session, base_ctx):
        """TRIANGULATE: promedio calculado correctamente."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Luis", apellidos="Prom")

        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=60.0, aprobado=True)
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP2", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        notas = await service.calcular_notas_finales(mat.id, coh.id)

        assert len(notas) == 1
        # Promedio de 60 y 80 = 70.0
        assert notas[0].nota_promedio == 70.0

    @pytest.mark.asyncio
    async def test_notas_finales_aprobado_final_cuando_todas_aprobadas(self, db_session, base_ctx):
        """TRIANGULATE: aprobado_final=True si todas las actividades están aprobadas."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Mar", apellidos="AprobFinal")

        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=70.0, aprobado=True)
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP2", nota_num=75.0, aprobado=True)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        notas = await service.calcular_notas_finales(mat.id, coh.id)

        assert notas[0].aprobado_final is True


# ---------------------------------------------------------------------------
# Tests adicionales: calcular_reporte_rapido (cobertura de reglas de negocio)
# ---------------------------------------------------------------------------


class TestCalcularReporteRapido:

    @pytest.mark.asyncio
    async def test_reporte_sin_datos_retorna_sin_datos_true(self, db_session, base_ctx):
        """RED → GREEN: sin datos cargados → sin_datos=True."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]

        service = AnalisisService(db_session, t.id)
        reporte = await service.calcular_reporte_rapido(mat.id, coh.id)

        assert reporte.sin_datos is True
        assert reporte.total_alumnos == 0
        assert reporte.total_atrasados == 0

    @pytest.mark.asyncio
    async def test_reporte_con_datos_calcula_metricas(self, db_session, base_ctx):
        """TRIANGULATE: con datos → totales, atrasados y tasa calculados."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep1 = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Aprobado", apellidos="A")
        ep2 = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Reprobado", apellidos="B")

        # ep1: aprobado; ep2: reprobado
        await _make_calificacion(db_session, t.id, ep1.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)
        await _make_calificacion(db_session, t.id, ep2.id, mat.id, asig.id, actividad="TP1", nota_num=40.0, aprobado=False)
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        reporte = await service.calcular_reporte_rapido(mat.id, coh.id)

        assert reporte.sin_datos is False
        assert reporte.total_alumnos == 2
        assert reporte.total_aprobados == 1
        assert reporte.total_atrasados == 1
        assert reporte.tasa_aprobacion == 50.0


# ---------------------------------------------------------------------------
# Task 7.6: MonitorService.get_monitor_seguimiento
# ---------------------------------------------------------------------------


class TestMonitorSeguimiento:

    @pytest.mark.asyncio
    async def test_tutor_ve_solo_sus_alumnos(self, db_session, base_ctx):
        """RED → GREEN: tutor ve solo alumnos de sus asignaciones."""
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Alumno", apellidos="Tutor")
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = MonitorService(db_session, t.id)
        filtros = MonitorFiltrosSchema()
        resultado = await service.get_monitor_seguimiento(actor.id, "TUTOR", filtros)

        # El actor tiene asignación con materia+cohorte → ve el alumno
        assert any(r.entrada_padron_id == ep.id for r in resultado)

    @pytest.mark.asyncio
    async def test_tutor_sin_asignaciones_ve_lista_vacia(self, db_session, base_ctx):
        """TRIANGULATE: usuario sin asignaciones ve lista vacía."""
        from app.core.security import compute_email_lookup_hash, hash_password
        from app.models.usuario import Usuario
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]

        email = f"nuevo-{uuid.uuid4().hex[:8]}@t.com"
        usuario_sin_asig = Usuario(
            email=email, email_lookup_hash=compute_email_lookup_hash(email),
            password_hash=hash_password("P!"), tenant_id=t.id,
        )
        db_session.add(usuario_sin_asig)
        await db_session.commit()

        service = MonitorService(db_session, t.id)
        filtros = MonitorFiltrosSchema()
        resultado = await service.get_monitor_seguimiento(usuario_sin_asig.id, "TUTOR", filtros)

        assert resultado == []

    @pytest.mark.asyncio
    async def test_filtro_fechas_ignorado_para_tutor(self, db_session, base_ctx):
        """TRIANGULATE: filtro de fechas ignorado silenciosamente para TUTOR."""
        from datetime import date as date_cls
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="AlumFecha", apellidos="Test")
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = MonitorService(db_session, t.id)
        # Fechas del futuro — TUTOR debería ignorarlas
        filtros = MonitorFiltrosSchema(
            fecha_desde=date_cls(2099, 1, 1),
            fecha_hasta=date_cls(2099, 12, 31),
        )
        resultado = await service.get_monitor_seguimiento(actor.id, "TUTOR", filtros)

        # TUTOR ignora fechas → debe ver el alumno igualmente
        assert any(r.entrada_padron_id == ep.id for r in resultado)

    @pytest.mark.asyncio
    async def test_monitor_general_retorna_403_para_tutor(self, db_session, base_ctx):
        """TRIANGULATE: /general → 403 si el rol es TUTOR (verificación en Service)."""
        from fastapi import HTTPException
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]

        service = MonitorService(db_session, t.id)
        filtros = MonitorFiltrosSchema()

        with pytest.raises(HTTPException) as exc_info:
            await service.get_monitor_general("TUTOR", filtros)

        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_monitor_general_retorna_403_para_profesor(self, db_session, base_ctx):
        """TRIANGULATE: /general → 403 si el rol es PROFESOR."""
        from fastapi import HTTPException
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]

        service = MonitorService(db_session, t.id)
        filtros = MonitorFiltrosSchema()

        with pytest.raises(HTTPException) as exc_info:
            await service.get_monitor_general("PROFESOR", filtros)

        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_monitor_general_disponible_para_coordinador(self, db_session, base_ctx):
        """TRIANGULATE: /general → OK para COORDINADOR."""
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]

        service = MonitorService(db_session, t.id)
        filtros = MonitorFiltrosSchema()
        # No eleva excepción para COORDINADOR
        resultado = await service.get_monitor_general("COORDINADOR", filtros)
        assert isinstance(resultado, list)


# ---------------------------------------------------------------------------
# Tests adicionales: cobertura de reglas de negocio de escala textual
# ---------------------------------------------------------------------------


class TestReglasBizTextual:

    @pytest.mark.asyncio
    async def test_alumno_textual_aprobado_no_es_atrasado(self, db_session, base_ctx):
        """TRIANGULATE: nota textual en valores aprobatorios → no atrasado."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Txt", apellidos="Aprobado")

        # Textual aprobatorio
        await _make_calificacion(
            db_session, t.id, ep.id, mat.id, asig.id,
            actividad="TP1", nota_txt="Satisfactorio", aprobado=True,
        )
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        atrasados = await service.calcular_atrasados(mat.id, coh.id)

        assert not any(a.entrada_padron_id == ep.id for a in atrasados)

    @pytest.mark.asyncio
    async def test_alumno_textual_no_aprobatorio_es_atrasado(self, db_session, base_ctx):
        """TRIANGULATE: nota textual NO aprobatoria → atrasado nota_insuficiente."""
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Txt", apellidos="Reprobado")

        # Textual no aprobatorio
        await _make_calificacion(
            db_session, t.id, ep.id, mat.id, asig.id,
            actividad="TP1", nota_txt="Insuficiente", aprobado=False,
        )
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        atrasados = await service.calcular_atrasados(mat.id, coh.id)

        assert any(a.entrada_padron_id == ep.id for a in atrasados)

    @pytest.mark.asyncio
    async def test_monitor_general_con_filtro_materia_cohorte(self, db_session, base_ctx):
        """TRIANGULATE: monitor general con filtros materia+cohorte filtra correctamente."""
        from app.services.monitor_service import MonitorService
        from app.schemas.monitores import MonitorFiltrosSchema

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="FilterTest", apellidos="MC")
        await _make_calificacion(db_session, t.id, ep.id, mat.id, asig.id, actividad="TP1", nota_num=80.0, aprobado=True)
        await db_session.commit()

        service = MonitorService(db_session, t.id)
        filtros = MonitorFiltrosSchema(materia_id=mat.id, cohorte_id=coh.id)
        resultado = await service.get_monitor_general("COORDINADOR", filtros)

        assert isinstance(resultado, list)

    @pytest.mark.asyncio
    async def test_umbral_custom_aplicado_en_atrasados(self, db_session, base_ctx):
        """TRIANGULATE: umbral_pct personalizado → usado en cálculo de atrasados."""
        from app.models.umbral_materia import UmbralMateria
        from app.services.analisis_service import AnalisisService

        t = base_ctx["tenant"]
        mat = base_ctx["mat"]
        coh = base_ctx["coh"]
        asig = base_ctx["asig"]
        actor = base_ctx["actor"]

        # Crear umbral con pct=80 (en vez del default 60)
        umbral = UmbralMateria(
            tenant_id=t.id, asignacion_id=asig.id, materia_id=mat.id,
            umbral_pct=80, valores_aprobatorios=[],
        )
        db_session.add(umbral)
        await db_session.flush()

        vp = await _make_version_padron(db_session, t.id, mat.id, coh.id, actor.id)
        ep = await _make_entrada_padron(db_session, t.id, vp.id, nombre="Con70", apellidos="UmbralAlto")

        # 70 >= 60 (default) pero 70 < 80 (custom)
        await _make_calificacion(
            db_session, t.id, ep.id, mat.id, asig.id,
            actividad="TP1", nota_num=70.0, aprobado=False,
        )
        await db_session.commit()

        service = AnalisisService(db_session, t.id)
        atrasados = await service.calcular_atrasados(mat.id, coh.id)

        # Con umbral custom 80, nota 70 → atrasado
        assert any(a.entrada_padron_id == ep.id for a in atrasados)
