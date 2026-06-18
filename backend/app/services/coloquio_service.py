"""
app/services/coloquio_service.py — Servicio de negocio para coloquios/evaluaciones (C-14).

Implementa:
  - crear_convocatoria: valida materia/cohorte y crea Evaluacion + auditoría COLOQUIO_CREAR
  - importar_alumnos: upsert masivo de alumnos habilitados + auditoría COLOQUIO_ALUMNO_IMPORTAR
  - reservar_turno: control atómico de cupos (SELECT FOR UPDATE) + auditoría COLOQUIO_RESERVA_CREAR
  - cancelar_reserva: cambia estado a Cancelada (no hard delete)
  - registrar_resultado: crea ResultadoEvaluacion + auditoría COLOQUIO_RESULTADO_REGISTRAR
  - modificar_resultado: actualiza nota_final + auditoría COLOQUIO_RESULTADO_MODIFICAR
  - cerrar_convocatoria: soft delete + cancelación masiva de reservas activas

Reglas duras cumplidas:
  - tenant_id SIEMPRE desde la sesión (repo context), nunca del body
  - RBAC: los guards están en los routers; el servicio no verifica permisos directamente
  - Auditoría: todos los eventos relevantes se registran
  - Sin hard delete
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cohorte import Cohorte
from app.models.evaluacion import (
    Evaluacion,
    EvaluacionTipo,
    ReservaEvaluacion,
    ReservaEstado,
    ResultadoEvaluacion,
)
from app.models.materia import Materia
from app.models.usuario import Usuario
from app.repositories.audit_repo import AuditRepository
from app.repositories.evaluacion_alumno_repo import EvaluacionAlumnoRepository
from app.repositories.evaluacion_repo import EvaluacionRepository
from app.repositories.reserva_repo import ReservaRepository
from app.repositories.resultado_repo import ResultadoRepository
from app.schemas.coloquio import (
    AlumnosImportResult,
    ConvocatoriaCreate,
    ConvocatoriaOut,
    ConvocatoriaUpdate,
    MetricasColoquiosOut,
    ReservaOut,
    ResultadoOut,
)


class ColoquioService:
    """Servicio de negocio para el módulo de coloquios.

    Toda la lógica de dominio (cupos, habilitación, unicidad de reservas/resultados)
    vive aquí. Los repositories se usan para acceso a DB. Los routers usan este servicio.
    """

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._evaluacion_repo = EvaluacionRepository(session, tenant_id)
        self._reserva_repo = ReservaRepository(session, tenant_id)
        self._resultado_repo = ResultadoRepository(session, tenant_id)
        self._ea_repo = EvaluacionAlumnoRepository(session)
        self._audit_repo = AuditRepository(session)

    # ------------------------------------------------------------------
    # Task 5.1 — crear_convocatoria
    # ------------------------------------------------------------------

    async def crear_convocatoria(
        self,
        data: ConvocatoriaCreate,
        actor_id: uuid.UUID,
    ) -> ConvocatoriaOut:
        """Crea una nueva convocatoria de evaluación.

        Valida que materia y cohorte existan y pertenezcan al tenant.
        Registra auditoría COLOQUIO_CREAR.
        """
        await self._validar_materia(data.materia_id)
        await self._validar_cohorte(data.cohorte_id)

        evaluacion = Evaluacion(
            materia_id=data.materia_id,
            cohorte_id=data.cohorte_id,
            tipo=data.tipo,
            instancia=data.instancia,
            dias_disponibles=data.dias_disponibles,
            fecha_inicio=data.fecha_inicio,
            cupos_por_dia=data.cupos_por_dia,
        )
        await self._evaluacion_repo.add(evaluacion)
        await self._session.flush()

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COLOQUIO_CREAR",
            detalle={"evaluacion_id": str(evaluacion.id), "instancia": evaluacion.instancia},
        )

        return await self._build_convocatoria_out(evaluacion)

    # ------------------------------------------------------------------
    # Task 5.2 — importar_alumnos
    # ------------------------------------------------------------------

    async def importar_alumnos(
        self,
        evaluacion_id: uuid.UUID,
        alumno_ids: list[uuid.UUID],
        actor_id: uuid.UUID,
    ) -> AlumnosImportResult:
        """Importa (upsert) alumnos habilitados a una convocatoria.

        Valida que todos los alumno_ids pertenezcan al tenant.
        Registra auditoría COLOQUIO_ALUMNO_IMPORTAR.
        """
        evaluacion = await self._evaluacion_repo.get_by_id(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")

        if not alumno_ids:
            return AlumnosImportResult(total_vinculados=0, total_enviados=0)

        # Validar que todos los alumno_ids pertenecen al tenant
        invalidos = await self._validar_alumnos_tenant(alumno_ids)
        if invalidos:
            raise HTTPException(
                status_code=422,
                detail=f"Los siguientes usuario_ids no pertenecen al tenant: {invalidos}",
            )

        total = await self._ea_repo.importar(
            evaluacion_id=evaluacion_id,
            alumno_ids=alumno_ids,
            tenant_id=self._tenant_id,
        )

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COLOQUIO_ALUMNO_IMPORTAR",
            detalle={"evaluacion_id": str(evaluacion_id)},
            filas_afectadas=len(alumno_ids),
        )

        return AlumnosImportResult(total_vinculados=total, total_enviados=len(alumno_ids))

    # ------------------------------------------------------------------
    # Task 5.3 — reservar_turno
    # ------------------------------------------------------------------

    async def reservar_turno(
        self,
        evaluacion_id: uuid.UUID,
        alumno_id: uuid.UUID,
        fecha_hora: datetime,
        actor_id: uuid.UUID,
    ) -> ReservaOut:
        """Reserva un turno con control atómico de cupos (SELECT FOR UPDATE).

        Flujo:
          (a) Verificar habilitación del alumno → 403 si no habilitado
          (b) SELECT FOR UPDATE sobre Evaluacion (lock pesimista)
          (c) Calcular cupos libres → 409 si cupos == 0
          (d) Verificar no-duplicado activo → 409 si ya existe
          (e) Crear ReservaEvaluacion
          (f) Auditoría COLOQUIO_RESERVA_CREAR

        Decisión D2: todo en la misma transacción para atomicidad.
        """
        # (a) Verificar habilitación
        habilitado = await self._ea_repo.alumno_habilitado(evaluacion_id, alumno_id)
        if not habilitado:
            raise HTTPException(
                status_code=403,
                detail="El alumno no está habilitado para esta convocatoria",
            )

        # (b) Lock pesimista sobre la Evaluacion
        evaluacion = await self._evaluacion_repo.get_for_update(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")

        # (c) Verificar cupos libres
        reservas_activas = await self._reserva_repo.count_activas(evaluacion_id)
        cupos_totales = evaluacion.dias_disponibles * evaluacion.cupos_por_dia
        cupos_libres = cupos_totales - reservas_activas
        if cupos_libres <= 0:
            raise HTTPException(status_code=409, detail="No hay cupos disponibles en esta convocatoria")

        # (d) Verificar no-duplicado
        reserva_existente = await self._reserva_repo.get_activa_por_alumno_evaluacion(
            alumno_id, evaluacion_id
        )
        if reserva_existente is not None:
            raise HTTPException(
                status_code=409,
                detail="El alumno ya tiene una reserva activa en esta convocatoria",
            )

        # (e) Crear reserva
        reserva = ReservaEvaluacion(
            evaluacion_id=evaluacion_id,
            alumno_id=alumno_id,
            fecha_hora=fecha_hora,
            estado=ReservaEstado.activa,
        )
        await self._reserva_repo.add(reserva)
        await self._session.flush()

        # (f) Auditoría
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COLOQUIO_RESERVA_CREAR",
            detalle={
                "evaluacion_id": str(evaluacion_id),
                "alumno_id": str(alumno_id),
                "reserva_id": str(reserva.id),
            },
        )

        return ReservaOut.model_validate(reserva)

    # ------------------------------------------------------------------
    # Task 5.4 — cancelar_reserva
    # ------------------------------------------------------------------

    async def cancelar_reserva(
        self,
        reserva_id: uuid.UUID,
        alumno_id: uuid.UUID,
    ) -> None:
        """Cancela una reserva propia del alumno (estado → Cancelada).

        No es hard delete. El cupo queda disponible para otros.
        """
        reserva = await self._reserva_repo.get_by_id(reserva_id)
        if reserva is None or reserva.estado == ReservaEstado.cancelada:
            raise HTTPException(status_code=404, detail="Reserva no encontrada o ya cancelada")

        if reserva.alumno_id != alumno_id:
            raise HTTPException(status_code=403, detail="No puedes cancelar una reserva de otro alumno")

        reserva.estado = ReservaEstado.cancelada
        self._session.add(reserva)
        await self._session.flush()

    # ------------------------------------------------------------------
    # Task 5.5 — registrar_resultado / modificar_resultado
    # ------------------------------------------------------------------

    async def registrar_resultado(
        self,
        evaluacion_id: uuid.UUID,
        alumno_id: uuid.UUID,
        nota_final: str,
        actor_id: uuid.UUID,
    ) -> ResultadoOut:
        """Registra la nota final de un alumno en una convocatoria.

        Verifica unicidad (un resultado por par evaluacion-alumno).
        Registra auditoría COLOQUIO_RESULTADO_REGISTRAR.
        """
        evaluacion = await self._evaluacion_repo.get_by_id(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")

        # Verificar que el alumno existe y pertenece al tenant
        alumno = await self._get_usuario_tenant(alumno_id)
        if alumno is None:
            raise HTTPException(status_code=404, detail="Alumno no encontrado")

        # Verificar unicidad
        existente = await self._resultado_repo.get_por_alumno_evaluacion(alumno_id, evaluacion_id)
        if existente is not None:
            raise HTTPException(
                status_code=409,
                detail="Ya existe un resultado registrado para este alumno en esta convocatoria",
            )

        resultado = ResultadoEvaluacion(
            evaluacion_id=evaluacion_id,
            alumno_id=alumno_id,
            nota_final=nota_final,
        )
        await self._resultado_repo.add(resultado)
        await self._session.flush()

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COLOQUIO_RESULTADO_REGISTRAR",
            detalle={
                "evaluacion_id": str(evaluacion_id),
                "alumno_id": str(alumno_id),
                "resultado_id": str(resultado.id),
            },
        )

        return self._build_resultado_out(resultado, alumno)

    async def modificar_resultado(
        self,
        resultado_id: uuid.UUID,
        nota_final: str,
        actor_id: uuid.UUID,
    ) -> ResultadoOut:
        """Modifica la nota_final de un resultado existente.

        Registra auditoría COLOQUIO_RESULTADO_MODIFICAR con nota anterior y nueva.
        """
        resultado = await self._resultado_repo.get_by_id(resultado_id)
        if resultado is None:
            raise HTTPException(status_code=404, detail="Resultado no encontrado")

        nota_anterior = resultado.nota_final
        resultado.nota_final = nota_final
        self._session.add(resultado)
        await self._session.flush()

        alumno = await self._get_usuario_tenant(resultado.alumno_id)

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="COLOQUIO_RESULTADO_MODIFICAR",
            detalle={
                "resultado_id": str(resultado_id),
                "nota_anterior": nota_anterior,
                "nota_nueva": nota_final,
            },
        )

        return self._build_resultado_out(resultado, alumno)

    # ------------------------------------------------------------------
    # Task 5.6 — cerrar_convocatoria
    # ------------------------------------------------------------------

    async def cerrar_convocatoria(
        self,
        evaluacion_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> None:
        """Cierra (soft delete) una convocatoria y cancela todas sus reservas activas.

        Operación en una sola transacción:
          1. Soft delete de la Evaluacion
          2. Cancelación masiva de ReservaEvaluacion activas asociadas
        """
        evaluacion = await self._evaluacion_repo.get_by_id(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")

        # Cancelar masivamente todas las reservas activas
        reservas_activas = await self._reserva_repo.get_activas_por_evaluacion(evaluacion_id)
        for reserva in reservas_activas:
            reserva.estado = ReservaEstado.cancelada
            self._session.add(reserva)

        # Soft delete de la convocatoria
        evaluacion.deleted_at = datetime.now(timezone.utc)
        self._session.add(evaluacion)
        await self._session.flush()

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------

    async def listar_convocatorias(self) -> list[ConvocatoriaOut]:
        """Lista todas las convocatorias activas del tenant con métricas."""
        evaluaciones = await self._evaluacion_repo.list()
        result = []
        for ev in evaluaciones:
            out = await self._build_convocatoria_out(ev)
            result.append(out)
        return result

    async def listar_mis_convocatorias(self, alumno_id: uuid.UUID) -> list[ConvocatoriaOut]:
        """Lista las convocatorias para las que el alumno está habilitado."""
        ids_habilitadas = await self._ea_repo.list_evaluacion_ids_por_alumno(alumno_id)
        if not ids_habilitadas:
            return []
        evaluaciones = await self._evaluacion_repo.list()
        result = []
        for ev in evaluaciones:
            if ev.id in ids_habilitadas:
                out = await self._build_convocatoria_out(ev)
                result.append(out)
        return result

    async def get_convocatoria(self, evaluacion_id: uuid.UUID) -> ConvocatoriaOut:
        """Obtiene una convocatoria por ID con métricas."""
        evaluacion = await self._evaluacion_repo.get_by_id(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")
        return await self._build_convocatoria_out(evaluacion)

    async def actualizar_convocatoria(
        self,
        evaluacion_id: uuid.UUID,
        data: ConvocatoriaUpdate,
    ) -> ConvocatoriaOut:
        """Actualiza campos de una convocatoria existente."""
        evaluacion = await self._evaluacion_repo.get_by_id(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")

        if data.instancia is not None:
            evaluacion.instancia = data.instancia
        if data.dias_disponibles is not None:
            evaluacion.dias_disponibles = data.dias_disponibles
        if data.cupos_por_dia is not None:
            evaluacion.cupos_por_dia = data.cupos_por_dia
        if data.fecha_inicio is not None:
            evaluacion.fecha_inicio = data.fecha_inicio

        self._session.add(evaluacion)
        await self._session.flush()
        return await self._build_convocatoria_out(evaluacion)

    async def get_metricas(self) -> MetricasColoquiosOut:
        """Métricas globales del módulo de coloquios para el tenant."""
        datos = await self._evaluacion_repo.get_metricas()
        return MetricasColoquiosOut(
            total_alumnos_convocados=datos["total_alumnos_convocados"],
            convocatorias_activas=datos["convocatorias_activas"],
            reservas_activas=datos["reservas_activas"],
            notas_registradas=datos["notas_registradas"],
        )

    async def listar_resultados(self, evaluacion_id: uuid.UUID) -> list[ResultadoOut]:
        """Lista resultados de una convocatoria con datos del alumno."""
        evaluacion = await self._evaluacion_repo.get_by_id(evaluacion_id)
        if evaluacion is None:
            raise HTTPException(status_code=404, detail="Convocatoria no encontrada")

        resultados = await self._resultado_repo.get_por_evaluacion(evaluacion_id)
        out = []
        for r in resultados:
            alumno = await self._get_usuario_tenant(r.alumno_id)
            out.append(self._build_resultado_out(r, alumno))
        return out

    # ------------------------------------------------------------------
    # Helpers privados
    # ------------------------------------------------------------------

    async def _validar_materia(self, materia_id: uuid.UUID) -> None:
        stmt = select(Materia).where(
            Materia.id == materia_id,
            Materia.tenant_id == self._tenant_id,
            Materia.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        if result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Materia no encontrada en el tenant")

    async def _validar_cohorte(self, cohorte_id: uuid.UUID) -> None:
        stmt = select(Cohorte).where(
            Cohorte.id == cohorte_id,
            Cohorte.tenant_id == self._tenant_id,
            Cohorte.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        if result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Cohorte no encontrada en el tenant")

    async def _validar_alumnos_tenant(self, alumno_ids: list[uuid.UUID]) -> list[str]:
        """Retorna lista de IDs inválidos (no pertenecen al tenant)."""
        stmt = select(Usuario.id).where(
            Usuario.id.in_(alumno_ids),
            Usuario.tenant_id == self._tenant_id,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        ids_validos = {row[0] for row in result.fetchall()}
        return [str(aid) for aid in alumno_ids if aid not in ids_validos]

    async def _get_usuario_tenant(self, alumno_id: uuid.UUID) -> Usuario | None:
        stmt = select(Usuario).where(
            Usuario.id == alumno_id,
            Usuario.tenant_id == self._tenant_id,
            Usuario.deleted_at.is_(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def _build_convocatoria_out(self, evaluacion: Evaluacion) -> ConvocatoriaOut:
        """Construye ConvocatoriaOut con métricas calculadas on-the-fly."""
        reservas_activas = await self._reserva_repo.count_activas(evaluacion.id)
        convocados = await self._ea_repo.count_convocados(evaluacion.id)
        cupos_totales = evaluacion.dias_disponibles * evaluacion.cupos_por_dia
        cupos_libres = max(0, cupos_totales - reservas_activas)

        data = {
            "id": evaluacion.id,
            "tenant_id": evaluacion.tenant_id,
            "materia_id": evaluacion.materia_id,
            "cohorte_id": evaluacion.cohorte_id,
            "tipo": evaluacion.tipo,
            "instancia": evaluacion.instancia,
            "dias_disponibles": evaluacion.dias_disponibles,
            "fecha_inicio": evaluacion.fecha_inicio,
            "cupos_por_dia": evaluacion.cupos_por_dia,
            "created_at": evaluacion.created_at,
            "cupos_libres": cupos_libres,
            "convocados": convocados,
            "reservas_activas": reservas_activas,
        }
        return ConvocatoriaOut(**data)

    def _build_resultado_out(
        self,
        resultado: ResultadoEvaluacion,
        alumno: Usuario | None,
    ) -> ResultadoOut:
        """Construye ResultadoOut con datos del alumno enriquecidos."""
        return ResultadoOut(
            id=resultado.id,
            tenant_id=resultado.tenant_id,
            evaluacion_id=resultado.evaluacion_id,
            alumno_id=resultado.alumno_id,
            nota_final=resultado.nota_final,
            created_at=resultado.created_at,
            nombre_alumno=getattr(alumno, "nombre", None) if alumno else None,
            apellidos_alumno=getattr(alumno, "apellidos", None) if alumno else None,
        )
