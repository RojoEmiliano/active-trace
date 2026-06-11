## Context

C-18 agrega el módulo económico del sistema. El backend ya tiene: auth (C-03), modelos base (C-02), usuarios con datos bancarios y flag `facturador` (C-07), y auditoría (C-05). C-18 se apoya directamente en esos cimientos. Los únicos consumidores son el router propio y, más adelante, C-24 (frontend).

## Goals / Non-Goals

**Goals**
- Calcular liquidaciones de período aplicando la fórmula RN-34: `Total = Base(rol) + Σ(Plus(grupo, rol) × N_comisiones_grupo)`
- Inmutabilidad garantizada de liquidaciones cerradas (RN-22)
- Grilla salarial con vigencia temporal (RN-31)
- Segmentación NEXO / factura / general en KPIs (RN-36 / RN-38)
- ABM de facturas con estados pendiente/abonada (RN-39)

**Non-Goals**
- Pago efectivo (integración bancaria) — solo registro
- Cálculo de retenciones impositivas
- Integración con AFIP o ARCA

## Decisions

**D-01 — Cálculo de liquidación en el Service, no en la migración ni en triggers SQL**  
El `LiquidacionService.calcular_periodo(cohorte_id, periodo)` lee `Asignacion` vigentes, busca `SalarioBase` y `SalarioPlus` por período, aplica la fórmula y genera `Liquidacion`. Se persiste el resultado denormalizado (`monto_base`, `monto_plus`, `total`) para garantizar inmutabilidad histórica aunque cambie la grilla en el futuro.

**D-02 — `periodo` como texto `AAAA-MM`**  
Evita dependencias de tipo Date en el modelo. Simple de serializar/filtrar en la API. Comparación lexicográfica es correcta para ordenamiento.

**D-03 — Inmutabilidad por estado `cerrada` en capa de servicio**  
El `LiquidacionService.cerrar(id)` verifica `estado == "abierta"` antes de hacer la transición. El repositorio no impone restricción SQL (no trigger, no check constraint) para mantener la lógica en Python y testearla con TDD.

**D-04 — `es_nexo` calculado al momento de `calcular_periodo`**  
Se setea `es_nexo = (rol == "nexo")`. No es un dato de entrada — se deriva del rol en el momento del cálculo.

**D-05 — Módulos `liquidaciones` y `facturas` por separado**  
Cada uno tiene su propio router, service y repository. La lógica de liquidación no depende de la de facturas. La segmentación de KPIs (`/liquidaciones/kpis`) llama a ambos repositories.

**D-06 — `SalarioBase` y `SalarioPlus` en el mismo módulo `liquidaciones`**  
Son la grilla salarial — semánticamente pertenecen a liquidaciones. Expondrán rutas bajo `/api/v1/liquidaciones/grilla/base` y `/api/v1/liquidaciones/grilla/plus`.

## Risks / Trade-offs

- **[Risk] Docente sin grilla vigente** → `calcular_periodo` levanta `LiquidacionError` si no existe `SalarioBase` para el rol del docente en el período. El frontend debe mostrar el error con instrucciones para configurar la grilla.
- **[Risk] Recálculo sobre liquidación cerrada** → rechazado con 409 Conflict en el endpoint de cálculo.
- **[Trade-off] Denormalización de montos** → favorece inmutabilidad histórica a costa de mayor storage. Beneficio supera el costo.

## Migration Plan

1. Migración `0018_liquidaciones_y_honorarios`: crea `salario_base`, `salario_plus`, `liquidacion`, `factura`.
2. No hay datos existentes a migrar — tablas nuevas.
3. Rollback: `alembic downgrade -1`.

## Open Questions

_(ninguna — PA-22, PA-23, PA-25 cerradas en KB)_
