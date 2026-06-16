"""
app/services/liquidacion_service.py — Servicio de negocio para liquidaciones (C-18).

Implementa:
  - calcular_periodo: aplica RN-34 para cada docente no-facturante de la cohorte
  - cerrar_periodo: transiciona liquidaciones a cerrada (RN-22)
  - get_kpis: segmentación contable por rol/nexo/facturante (RN-36, RN-38)
  - CRUD de grilla salarial (SalarioBase, SalarioPlus)

Fórmula RN-34:
  Total = Base(rol, periodo) + Σ( Plus(grupo, rol, periodo).monto × N_comisiones_por_categoria )

  El campo materia.categoria (RN-33) permite agrupar las comisiones por categoría.
  Las materias sin categoría se agrupan bajo la clave "sin_categoria".
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asignacion import Asignacion
from app.models.liquidacion import LiquidacionEstado
from app.models.materia import Materia
from app.models.rol import Rol
from app.models.usuario import Usuario
from app.repositories.audit_repo import AuditRepository
from app.repositories.factura_repo import FacturaRepository
from app.repositories.liquidacion_repo import LiquidacionRepository
from app.repositories.salario_base_repo import SalarioBaseRepository
from app.repositories.salario_plus_repo import SalarioPlusRepository
from app.schemas.liquidacion import (
    CalcularPeriodoRequest,
    CerrarPeriodoRequest,
    HistorialPeriodoOut,
    KpisLiquidacionOut,
    LiquidacionConNombres,
    LiquidacionOut,
    SalarioBaseCreate,
    SalarioBaseOut,
    SalarioBaseUpdate,
    SalarioPlusCreate,
    SalarioPlusOut,
    SalarioPlusUpdate,
)


def _first_day(periodo: str) -> date:
    year, month = int(periodo[:4]), int(periodo[5:7])
    return date(year, month, 1)


class LiquidacionService:
    """Servicio de negocio para el módulo de liquidaciones y grilla salarial."""

    def __init__(self, session: AsyncSession, tenant_id: uuid.UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id
        self._base_repo = SalarioBaseRepository(session, tenant_id)
        self._plus_repo = SalarioPlusRepository(session, tenant_id)
        self._liq_repo = LiquidacionRepository(session, tenant_id)
        self._audit_repo = AuditRepository(session)

    # ------------------------------------------------------------------
    # Grilla salarial — SalarioBase
    # ------------------------------------------------------------------

    async def listar_grilla_base(self) -> list[SalarioBaseOut]:
        rows = await self._base_repo.list()
        return [SalarioBaseOut.model_validate(r) for r in rows]

    async def crear_grilla_base(
        self, actor_id: uuid.UUID, data: SalarioBaseCreate
    ) -> SalarioBaseOut:
        obj = await self._base_repo.create(data.model_dump())
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GRILLA_BASE_CREAR",
            detalle={"entidad": "salario_base", "id": str(obj.id), "rol": obj.rol, "monto": str(obj.monto)},
        )
        return SalarioBaseOut.model_validate(obj)

    async def actualizar_grilla_base(
        self, actor_id: uuid.UUID, obj_id: uuid.UUID, data: SalarioBaseUpdate
    ) -> SalarioBaseOut:
        update_dict = {k: v for k, v in data.model_dump().items() if v is not None}
        obj = await self._base_repo.update(obj_id, update_dict)
        if obj is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SalarioBase no encontrado")
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GRILLA_BASE_ACTUALIZAR",
            detalle={"entidad": "salario_base", "id": str(obj.id), **{k: str(v) for k, v in update_dict.items()}},
        )
        return SalarioBaseOut.model_validate(obj)

    async def eliminar_grilla_base(self, actor_id: uuid.UUID, obj_id: uuid.UUID) -> None:
        deleted = await self._base_repo.soft_delete(obj_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SalarioBase no encontrado")
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GRILLA_BASE_ELIMINAR",
            detalle={"entidad": "salario_base", "id": str(obj_id)},
        )

    # ------------------------------------------------------------------
    # Grilla salarial — SalarioPlus
    # ------------------------------------------------------------------

    async def listar_grilla_plus(self) -> list[SalarioPlusOut]:
        rows = await self._plus_repo.list()
        return [SalarioPlusOut.model_validate(r) for r in rows]

    async def crear_grilla_plus(
        self, actor_id: uuid.UUID, data: SalarioPlusCreate
    ) -> SalarioPlusOut:
        obj = await self._plus_repo.create(data.model_dump())
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GRILLA_PLUS_CREAR",
            detalle={"entidad": "salario_plus", "id": str(obj.id), "grupo": obj.grupo, "rol": obj.rol, "monto": str(obj.monto)},
        )
        return SalarioPlusOut.model_validate(obj)

    async def actualizar_grilla_plus(
        self, actor_id: uuid.UUID, obj_id: uuid.UUID, data: SalarioPlusUpdate
    ) -> SalarioPlusOut:
        update_dict = {k: v for k, v in data.model_dump().items() if v is not None}
        obj = await self._plus_repo.update(obj_id, update_dict)
        if obj is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SalarioPlus no encontrado")
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GRILLA_PLUS_ACTUALIZAR",
            detalle={"entidad": "salario_plus", "id": str(obj.id), **{k: str(v) for k, v in update_dict.items()}},
        )
        return SalarioPlusOut.model_validate(obj)

    async def eliminar_grilla_plus(self, actor_id: uuid.UUID, obj_id: uuid.UUID) -> None:
        deleted = await self._plus_repo.soft_delete(obj_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SalarioPlus no encontrado")
        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="GRILLA_PLUS_ELIMINAR",
            detalle={"entidad": "salario_plus", "id": str(obj_id)},
        )

    # ------------------------------------------------------------------
    # Liquidaciones — calcular
    # ------------------------------------------------------------------

    async def calcular_periodo(
        self, actor_id: uuid.UUID, req: CalcularPeriodoRequest
    ) -> list[LiquidacionOut]:
        """Calcula liquidaciones para todos los docentes de una cohorte en el período.

        Aplica RN-34: Total = Base(rol) + Σ(Plus(grupo, rol, periodo).monto × N_comisiones)

        El plus se calcula agrupando las asignaciones por categoría de materia
        (RN-33). Si la materia no tiene categoría, se agrupa bajo "sin_categoria"
        como fallback. Cada plus vigente se multiplica por la cantidad de comisiones
        del docente en esa categoría.

        Raises:
            409 si ya existe alguna liquidación cerrada para el período/cohorte.
            422 si no existe SalarioBase vigente para algún rol encontrado.
        """
        if await self._liq_repo.hay_cerradas(req.cohorte_id, req.periodo):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El período {req.periodo} ya fue cerrado para esta cohorte.",
            )

        ref = _first_day(req.periodo)
        asignaciones = await self._get_asignaciones_vigentes(req.cohorte_id, ref)

        plus_vigentes = await self._plus_repo.get_vigentes_por_periodo(req.periodo)

        # Agrupar asignaciones por (usuario_id, rol_nombre, categoria)
        docentes: dict[uuid.UUID, dict] = {}
        for asig, rol_nombre, facturador, categoria in asignaciones:
            uid = asig.usuario_id
            cat_key = categoria or "sin_categoria"
            if uid not in docentes:
                docentes[uid] = {
                    "rol": rol_nombre,
                    "facturador": facturador,
                    "n_por_categoria": {},
                }
            n = len(asig.comisiones) if asig.comisiones else 1
            docentes[uid]["n_por_categoria"][cat_key] = (
                docentes[uid]["n_por_categoria"].get(cat_key, 0) + n
            )

        resultados: list[LiquidacionOut] = []
        for usuario_id, info in docentes.items():
            rol_nombre: str = info["rol"]
            facturador: bool = info["facturador"]
            n_por_categoria: dict[str, int] = info["n_por_categoria"]

            base = await self._base_repo.get_vigente(rol_nombre, req.periodo)
            if base is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        f"No existe SalarioBase vigente para rol '{rol_nombre}' "
                        f"en el período {req.periodo}."
                    ),
                )

            monto_base = Decimal(str(base.monto))
            monto_plus = Decimal("0")
            for cat_key, n_comisiones in n_por_categoria.items():
                monto_plus += sum(
                    Decimal(str(p.monto)) * n_comisiones
                    for p in plus_vigentes
                    if p.rol == rol_nombre and p.grupo == cat_key
                )
            total = monto_base + monto_plus
            es_nexo = rol_nombre.lower() == "nexo"

            existing = await self._liq_repo.get_by_usuario_periodo(
                usuario_id, req.cohorte_id, req.periodo
            )

            if existing is not None:
                updated = await self._liq_repo.update(existing.id, {
                    "rol": rol_nombre,
                    "monto_base": monto_base,
                    "monto_plus": monto_plus,
                    "total": total,
                    "es_nexo": es_nexo,
                    "excluido_por_factura": facturador,
                })
                resultados.append(LiquidacionOut.model_validate(updated))
            else:
                created = await self._liq_repo.create({
                    "tenant_id": self._tenant_id,
                    "usuario_id": usuario_id,
                    "cohorte_id": req.cohorte_id,
                    "periodo": req.periodo,
                    "rol": rol_nombre,
                    "monto_base": monto_base,
                    "monto_plus": monto_plus,
                    "total": total,
                    "es_nexo": es_nexo,
                    "excluido_por_factura": facturador,
                    "estado": LiquidacionEstado.abierta,
                })
                resultados.append(LiquidacionOut.model_validate(created))

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="LIQUIDACION_CALCULAR",
            detalle={"cohorte_id": str(req.cohorte_id), "periodo": req.periodo, "docentes": len(resultados)},
        )

        return resultados

    async def listar_liquidaciones(
        self,
        cohorte_id: uuid.UUID,
        periodo: str,
        usuario_id: uuid.UUID | None = None,
    ) -> list[LiquidacionConNombres]:
        rows = await self._liq_repo.get_by_periodo_con_nombres(cohorte_id, periodo)
        if usuario_id is not None:
            rows = [r for r in rows if r.liquidacion.usuario_id == usuario_id]
        result = []
        for row in rows:
            liq = row.liquidacion
            result.append(LiquidacionConNombres(
                id=liq.id,
                tenant_id=liq.tenant_id,
                usuario_id=liq.usuario_id,
                usuario_nombre=row.usuario_nombre or "",
                usuario_apellidos=row.usuario_apellidos or "",
                cohorte_id=liq.cohorte_id,
                periodo=liq.periodo,
                rol=liq.rol,
                monto_base=liq.monto_base,
                monto_plus=liq.monto_plus,
                total=liq.total,
                es_nexo=liq.es_nexo,
                excluido_por_factura=liq.excluido_por_factura,
                estado=liq.estado,
                created_at=liq.created_at,
                updated_at=liq.updated_at,
            ))
        return result

    # ------------------------------------------------------------------
    # Liquidaciones — cerrar
    # ------------------------------------------------------------------

    async def cerrar_periodo(
        self, actor_id: uuid.UUID, req: CerrarPeriodoRequest
    ) -> dict:
        """Cierra todas las liquidaciones abiertas del período (RN-22).

        Raises:
            409 si ya están todas cerradas.
        """
        if await self._liq_repo.hay_cerradas(req.cohorte_id, req.periodo):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El período {req.periodo} ya fue cerrado.",
            )

        n = await self._liq_repo.cerrar_todas(req.cohorte_id, req.periodo)
        if n == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"No hay liquidaciones abiertas para el período {req.periodo}.",
            )

        await self._audit_repo.create(
            actor_id=actor_id,
            tenant_id=self._tenant_id,
            accion="LIQUIDACION_CERRAR",
            detalle={"cohorte_id": str(req.cohorte_id), "periodo": req.periodo, "cerradas": n},
        )
        return {"periodo": req.periodo, "cerradas": n}

    # ------------------------------------------------------------------
    # KPIs
    # ------------------------------------------------------------------

    async def get_kpis(
        self, cohorte_id: uuid.UUID, periodo: str
    ) -> KpisLiquidacionOut:
        """Retorna KPIs de segmentación contable del período (RN-38)."""
        rows = await self._liq_repo.get_by_periodo(cohorte_id, periodo)

        total_general = sum(
            Decimal(str(r.total)) for r in rows if not r.excluido_por_factura
        )
        total_nexo = sum(
            Decimal(str(r.total)) for r in rows if r.es_nexo and not r.excluido_por_factura
        )

        factura_repo = FacturaRepository(self._session, self._tenant_id)
        facturas = await factura_repo.list_filtrado(periodo=periodo)
        total_facturantes = sum(
            Decimal(str(f.monto)) for f in facturas if f.monto is not None
        )
        docentes_facturantes = len({f.usuario_id for f in facturas})

        return KpisLiquidacionOut(
            total_general=total_general,
            total_nexo=total_nexo,
            total_facturantes=total_facturantes,
            docentes_liquidados=len([r for r in rows if not r.excluido_por_factura]),
            docentes_facturantes=docentes_facturantes,
        )

    async def get_historial(self, cohorte_id: uuid.UUID) -> list[HistorialPeriodoOut]:
        """Retorna períodos únicos con estado consolidado (para historial)."""
        # Busca todos los períodos de la cohorte sin filtrar deleted_at
        stmt = (
            select(
                Asignacion.cohorte_id,
            )
            .where(
                and_(
                    Asignacion.tenant_id == self._tenant_id,
                    Asignacion.cohorte_id == cohorte_id,
                )
            )
            .limit(1)
        )
        # Usamos el repo de liquidacion directamente con query ad-hoc
        from sqlalchemy import distinct, text as sa_text
        from app.models.liquidacion import Liquidacion

        stmt2 = (
            select(
                Liquidacion.periodo,
                Liquidacion.estado,
                Liquidacion.updated_at,
            )
            .where(
                and_(
                    Liquidacion.tenant_id == self._tenant_id,
                    Liquidacion.deleted_at.is_(None),
                    Liquidacion.cohorte_id == cohorte_id,
                )
            )
            .order_by(Liquidacion.periodo.desc())
        )
        result = await self._session.execute(stmt2)
        rows = result.all()

        # Consolidar por periodo
        periodos: dict[str, dict] = {}
        for row in rows:
            p = row.periodo
            if p not in periodos:
                periodos[p] = {"estado": row.estado, "updated_at": row.updated_at, "total": Decimal("0")}
            if row.estado == LiquidacionEstado.cerrada:
                periodos[p]["estado"] = LiquidacionEstado.cerrada
                if row.updated_at > periodos[p]["updated_at"]:
                    periodos[p]["updated_at"] = row.updated_at

        # Agregar totales
        for p in periodos:
            liq_rows = await self._liq_repo.get_by_periodo(cohorte_id, p)
            periodos[p]["total"] = sum(
                Decimal(str(r.total)) for r in liq_rows if not r.excluido_por_factura
            )

        return [
            HistorialPeriodoOut(
                periodo=p,
                cohorte_id=cohorte_id,
                estado=info["estado"],
                total_consolidado=info["total"],
                cerrada_at=info["updated_at"] if info["estado"] == LiquidacionEstado.cerrada else None,
            )
            for p, info in sorted(periodos.items(), reverse=True)
        ]

    # ------------------------------------------------------------------
    # Helper privado
    # ------------------------------------------------------------------

    async def _get_asignaciones_vigentes(
        self, cohorte_id: uuid.UUID, ref: date
    ) -> list[tuple[Asignacion, str, bool, str | None]]:
        """Devuelve (Asignacion, rol_nombre, facturador, materia_categoria)."""
        stmt = (
            select(Asignacion, Rol.nombre, Usuario.facturador, Materia.categoria)
            .join(Rol, Rol.id == Asignacion.rol_id)
            .join(Usuario, Usuario.id == Asignacion.usuario_id)
            .outerjoin(Materia, Materia.id == Asignacion.materia_id)
            .where(
                and_(
                    Asignacion.tenant_id == self._tenant_id,
                    Asignacion.deleted_at.is_(None),
                    Asignacion.cohorte_id == cohorte_id,
                    Asignacion.desde <= ref,
                    or_(
                        Asignacion.hasta.is_(None),
                        Asignacion.hasta >= ref,
                    ),
                    Usuario.deleted_at.is_(None),
                )
            )
        )
        result = await self._session.execute(stmt)
        return [(row[0], row[1], row[2], row[3]) for row in result.all()]
