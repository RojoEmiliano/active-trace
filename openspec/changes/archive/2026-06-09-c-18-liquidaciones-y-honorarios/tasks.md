# Tasks — c-18-liquidaciones-y-honorarios

## T-01 — Modelos ORM y migración

- [x] 1.1 Crear `backend/app/models/liquidacion.py` con `SalarioBase`, `SalarioPlus`, `Liquidacion` usando `TenantMixin`, `SoftDeleteMixin`, `TimestampMixin`
- [x] 1.2 Crear `backend/app/models/factura.py` con `Factura`
- [x] 1.3 Generar migración Alembic `20260609_0001_009_liquidaciones_y_honorarios`: tablas `salario_base`, `salario_plus`, `liquidacion`, `factura` con índices en `(tenant_id, rol, desde)`, `(tenant_id, cohorte_id, periodo)`, `(tenant_id, usuario_id, periodo)`

## T-02 — Schemas Pydantic

- [x] 2.1 `backend/app/schemas/liquidacion.py`: `SalarioBaseCreate`, `SalarioBaseOut`, `SalarioPlusCreate`, `SalarioPlusOut`, `LiquidacionOut`, `CalcularPeriodoRequest`, `CerrarPeriodoRequest`, `KpisLiquidacionOut`
- [x] 2.2 `backend/app/schemas/factura.py`: `FacturaCreate`, `FacturaOut`, `FacturaEstadoUpdate`

## T-03 — Repositories

- [x] 3.1 `backend/app/repositories/salario_base_repo.py`: `SalarioBaseRepository`
      `backend/app/repositories/salario_plus_repo.py`: `SalarioPlusRepository`
      `backend/app/repositories/liquidacion_repo.py`: `LiquidacionRepository`
  - `SalarioBaseRepository.get_vigente(rol, periodo)` → único registro cuya vigencia cubre el período
  - `SalarioPlusRepository.get_vigentes_por_periodo(periodo)` → lista todos los plus vigentes
  - `LiquidacionRepository.get_by_periodo(cohorte_id, periodo)` → lista liquidaciones del período
- [x] 3.2 `backend/app/repositories/factura_repo.py`: `FacturaRepository` con filtros por usuario, estado, período

## T-04 — Service de liquidaciones (lógica de negocio)

- [x] 4.1 `backend/app/services/liquidacion_service.py`: `LiquidacionService`
  - `calcular_periodo(actor_id, req)` → itera asignaciones vigentes, aplica fórmula RN-34, crea/actualiza `Liquidacion` abierta
  - `cerrar_periodo(actor_id, req)` → transición a `cerrada`, audit `LIQUIDACION_CERRAR`
  - `get_kpis(cohorte_id, periodo)` → totales por segmento
- [x] 4.2 `backend/app/services/factura_service.py`: `FacturaService`
  - `crear(actor_id, data)` → valida facturador, unicidad (usuario_id, periodo)
  - `cambiar_estado(actor_id, factura_id, data)` → solo pendiente→abonada

## T-05 — Routers

- [x] 5.1 `backend/app/api/v1/routers/liquidaciones.py`:
  - `GET/POST/PATCH/DELETE /api/v1/liquidaciones/grilla/base` — grilla base (guard `liquidaciones:configurar-salarios`)
  - `GET/POST/PATCH/DELETE /api/v1/liquidaciones/grilla/plus` — grilla plus (guard `liquidaciones:configurar-salarios`)
  - `POST /api/v1/liquidaciones/calcular` — calcular período (guard `liquidaciones:calcular`)
  - `GET /api/v1/liquidaciones` — listar (guard `liquidaciones:ver`)
  - `POST /api/v1/liquidaciones/cerrar` — cerrar período (guard `liquidaciones:cerrar`)
  - `GET /api/v1/liquidaciones/historial` — historial (guard `liquidaciones:ver`)
  - `GET /api/v1/liquidaciones/kpis` — KPIs (guard `liquidaciones:ver`)
- [x] 5.2 `backend/app/api/v1/routers/facturas.py`:
  - `GET/POST /api/v1/facturas` — listar y crear
  - `PATCH /api/v1/facturas/{id}/estado` — cambiar estado
  - `DELETE /api/v1/facturas/{id}` — soft delete
- [x] 5.3 Registrar ambos routers en `backend/app/main.py`

## T-06 — Tests (Strict TDD — RED → GREEN → TRIANGULATE)

- [x] 6.1 `tests/test_salario_repository.py`
  - RED: `test_get_vigente_returns_base_for_period` — SalarioBase con vigencia cubre el mes
  - GREEN: implementar `get_vigente`
  - TRIANGULATE: `test_get_vigente_returns_none_outside_range`, `test_get_vigente_abierta_vigencia`, `test_get_vigente_returns_none_despues_de_hasta`
- [x] 6.2 `tests/test_liquidacion_service.py`
  - RED: `test_calcular_periodo_formula_base_plus_n_comisiones` — verifica `total = base + plus × N`
  - GREEN: implementar `calcular_periodo`
  - TRIANGULATE: `test_calcular_sin_plus`, `test_calcular_nexo_flag`, `test_calcular_excluye_facturantes`
- [x] 6.3 `tests/test_cerrar_inmutabilidad.py`
  - RED: `test_cerrar_cambia_estado_a_cerrada`
  - GREEN: implementar `cerrar_periodo`
  - TRIANGULATE: `test_cerrar_ya_cerrada_devuelve_error_409`
- [x] 6.4 `tests/test_kpis.py`
  - RED: `test_kpis_segmenta_general_nexo_factura`
  - GREEN: implementar `get_kpis`
  - TRIANGULATE: `test_kpis_sin_facturantes`, `test_kpis_total_incluye_nexo`
- [x] 6.5 `tests/test_factura_router.py`
  - RED: `test_crear_factura_usuario_facturante`
  - GREEN: implementar POST `/api/v1/facturas`
  - TRIANGULATE: `test_crear_factura_usuario_no_facturante_devuelve_403`, `test_cambiar_estado_a_abonada`
