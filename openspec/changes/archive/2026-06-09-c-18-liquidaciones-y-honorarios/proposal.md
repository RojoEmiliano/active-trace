## Why

El módulo de liquidaciones y honorarios cierra el ciclo económico del sistema: sin él, el equipo de FINANZAS no puede calcular ni cerrar la remuneración docente, ni gestionar los comprobantes de quienes facturan de forma independiente. Es el último componente de backend pendiente antes del frontend de FINANZAS (C-24).

## What Changes

- Nuevos modelos ORM: `SalarioBase`, `SalarioPlus`, `Liquidacion`, `Factura`.
- Migración Alembic con las cuatro tablas y sus índices.
- Service `LiquidacionService` que implementa la fórmula Base + Σ(Plus × N_comisiones) por período.
- Inmutabilidad de liquidaciones cerradas (RN-22): endpoint de cierre con audit trail.
- Router `/api/v1/liquidaciones` con CRUD de grilla salarial (F10.4), cálculo de período (F10.1/FL-08), cierre (F10.2), historial (F10.3) y exportación.
- Router `/api/v1/facturas` con ABM de comprobantes de docentes facturantes (F10.5).
- KPIs de segmentación general / NEXO / factura (F10.6, RN-36/RN-38).
- Guard `liquidaciones:*` (FINANZAS); auditoría de cierre con `LIQUIDACION_CERRAR`.
- Tests: selección de base vigente por período, acumulación de plus con N comisiones, cálculo total, cierre inmutable, exclusión por factura, segmentación de KPIs.

## Capabilities

### New Capabilities

- `grilla-salarial`: ABM de `SalarioBase` y `SalarioPlus` con vigencia temporal por tenant.
- `liquidaciones`: cálculo automático del período, vista previa, cierre inmutable, historial.
- `facturas-docentes`: gestión de comprobantes de docentes facturantes (pendiente/abonada).

### Modified Capabilities

_(ninguna — todo es nuevo)_

## Impact

- **Backend**: nuevos módulos bajo `app/modules/liquidaciones/` y `app/modules/facturas/`.
- **Base de datos**: migración con `salario_base`, `salario_plus`, `liquidacion`, `factura` (4 tablas nuevas).
- **Dependencias**: requiere C-07 (usuarios con datos bancarios y modalidad de cobro, `facturador` flag); se consume desde C-24 (frontend FINANZAS).
- **Permisos nuevos**: `liquidaciones:ver`, `liquidaciones:calcular`, `liquidaciones:cerrar`, `liquidaciones:configurar-salarios`, `liquidaciones:exportar`, `facturas:ver`, `facturas:gestionar`.
