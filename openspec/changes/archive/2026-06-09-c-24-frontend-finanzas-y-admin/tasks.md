# Tasks — c-24-frontend-finanzas-y-admin

## T-01 — Feature Finanzas: types, services, hooks

- [x] 1.1 Crear `frontend/src/features/finanzas/types/index.ts`:
  - `SalarioBase`, `SalarioPlus`, `Liquidacion`, `KpisLiquidacion`, `HistorialPeriodo`, `Factura`
- [x] 1.2 Crear `frontend/src/features/finanzas/services/liquidacionService.ts`:
  - `getGrillaBase()`, `postGrillaBase()`, `patchGrillaBase()`, `deleteGrillaBase()`
  - `getGrillaPlus()`, `postGrillaPlus()`, `patchGrillaPlus()`, `deleteGrillaPlus()`
  - `getLiquidaciones(cohorteId, periodo, usuarioId?)`, `getKpis(cohorteId, periodo)`
  - `postCalcular(payload)`, `postCerrar(payload)`
  - `getHistorial(cohorteId)`
- [x] 1.3 Crear `frontend/src/features/finanzas/services/facturaService.ts`:
  - `getFacturas(params?)`, `postFactura()`, `patchFacturaEstado()`, `deleteFactura()`
- [x] 1.4 Crear `frontend/src/features/finanzas/hooks/useLiquidaciones.ts`:
  - `useGrillaBase()`, `useCreateGrillaBase()`, `useUpdateGrillaBase()`, `useDeleteGrillaBase()`
  - `useGrillaPlus()`, `useCreateGrillaPlus()`, `useUpdateGrillaPlus()`, `useDeleteGrillaPlus()`
  - `useLiquidaciones(cohorteId?, periodo?)`, `useKpis(cohorteId?, periodo?)`
  - `useCalcularPeriodo()`, `useCerrarPeriodo()`
  - `useHistorial(cohorteId?)`
- [x] 1.5 Crear `frontend/src/features/finanzas/hooks/useFacturas.ts`:
  - `useFacturas(params?)`, `useCreateFactura()`, `useMarcarAbonada()`, `useDeleteFactura()`

## T-02 — Feature Finanzas: páginas

- [x] 2.1 Crear `frontend/src/features/finanzas/pages/LiquidacionesPage.tsx`:
  - Selects cohorte_id + input periodo (AAAA-MM); query habilitada con `enabled: !!cohorteId && !!periodo`
  - 5 KPI cards: Total General, Total NEXO, Total Facturantes, Docentes Liquidados, Docentes Facturantes
  - Tabla docentes: usuario_id, rol, monto_base, monto_plus, total, badge es_nexo (amarillo), badge excluido (gris), badge estado (abierta/cerrada)
  - Botón "Calcular" (POST /calcular), Botón "Cerrar período" (POST /cerrar) — confirmación antes de cerrar
  - Links a `/liquidaciones/grilla` y `/liquidaciones/historial`
- [x] 2.2 Crear `frontend/src/features/finanzas/pages/GrillaSalarialPage.tsx`:
  - Tabs "Salario Base" | "Plus"
  - Cada tab: tabla con acciones editar/eliminar + form create al pie
  - Tab Base: rol (select 4 opciones), monto, desde, hasta (opcional)
  - Tab Plus: grupo (text), rol (select), descripcion (opcional), monto, desde, hasta (opcional)
- [x] 2.3 Crear `frontend/src/features/finanzas/pages/FacturasPage.tsx`:
  - Filtros: periodo (input), estado (select pendiente/abonada)
  - Tabla: usuario_id, periodo, detalle, monto (nullable), estado badge, abonada_at
  - Acciones: "Marcar abonada" (solo pendiente), "Eliminar" (solo pendiente)
  - Botón "Nueva factura" → form inline: usuario_id, periodo, detalle, monto (opcional)
- [x] 2.4 Crear `frontend/src/features/finanzas/pages/HistorialPage.tsx`:
  - Select cohorte_id; tabla: periodo, estado badge, total_consolidado, cerrada_at (solo lectura)

## T-03 — Feature Admin: types, services, hooks

- [x] 3.1 Crear `frontend/src/features/admin/types/index.ts`:
  - `Carrera`, `Cohorte`, `Materia`, `UsuarioAdmin`, `AuditLog`, `AuditPanel`
- [x] 3.2 Crear `frontend/src/features/admin/services/carreraService.ts`, `cohorteService.ts`, `materiaService.ts`, `usuarioAdminService.ts`, `auditoriaService.ts`
  - `getCarreras()`, `postCarrera()`, `patchCarrera()`
  - `getCohortes(carreraId?)`, `postCohorte()`, `patchCohorte()`
  - `getMaterias()`, `postMateria()`, `patchMateria()`
  - `getUsuarios(params?)`, `patchUsuarioEstado()`
  - `getAuditoriaLog(params?)`, `getAuditoriaPanel(params?)`
- [x] 3.3 Crear `frontend/src/features/admin/hooks/useAdmin.ts`:
  - `useCarreras()`, `useCreateCarrera()`, `useUpdateCarrera()`
  - `useCohortes(carreraId?)`, `useCreateCohorte()`, `useUpdateCohorte()`
  - `useMaterias()`, `useCreateMateria()`, `useUpdateMateria()`
  - `useUsuariosAdmin(params?)`, `useUpdateUsuarioEstado()`
  - `useAuditoriaLog(params?)`, `useAuditoriaPanel(params?)`

## T-04 — Feature Admin: páginas

- [x] 4.1 Crear `frontend/src/features/admin/pages/CarrerasPage.tsx`:
  - Tabla: codigo, nombre, estado badge; form create/edit (mode pattern de C-23); botón cambiar estado
- [x] 4.2 Crear `frontend/src/features/admin/pages/CohortesPage.tsx`:
  - Filtro select carrera_id; tabla: nombre, anio, vig_desde, estado badge; form create/edit con carrera_id select
- [x] 4.3 Crear `frontend/src/features/admin/pages/MateriasPage.tsx`:
  - Tabla: codigo, nombre, estado badge; form create/edit
- [x] 4.4 Crear `frontend/src/features/admin/pages/UsuariosPage.tsx`:
  - Filtro texto busqueda + select estado; tabla: nombre, email, estado badge, facturador chip; acción cambiar estado
- [x] 4.5 Crear `frontend/src/features/admin/pages/AuditoriaPage.tsx`:
  - Filtros: fecha_desde, fecha_hasta, accion (text); tabla: fecha_hora, actor_id, accion, detalle (truncado), filas_afectadas, ip

## T-05 — Router + menú

- [x] 5.1 Agregar rutas en `frontend/src/app/router.tsx`:
  - `/liquidaciones` → `LiquidacionesPage` (guard `liquidaciones:ver`)
  - `/liquidaciones/grilla` → `GrillaSalarialPage` (guard `liquidaciones:configurar-salarios`)
  - `/liquidaciones/facturas` → `FacturasPage` (guard `facturas:gestionar`)
  - `/liquidaciones/historial` → `HistorialPage` (guard `liquidaciones:ver`)
  - `/admin` → redirect a `/admin/usuarios`
  - `/admin/carreras` → `CarrerasPage` (guard `usuarios:ver`)
  - `/admin/cohortes` → `CohortesPage` (guard `usuarios:ver`)
  - `/admin/materias` → `MateriasPage` (guard `usuarios:ver`)
  - `/admin/usuarios` → `UsuariosPage` (guard `usuarios:ver`)
  - `/admin/auditoria` → `AuditoriaPage` (guard `auditoria:ver`)
- [x] 5.2 Verificar que `menuConfig.ts` ya tiene entradas para `/liquidaciones` y `/admin` (ya están — sin cambios)

## T-06 — Tests

- [x] 6.1 `frontend/src/features/finanzas/__tests__/LiquidacionesPage.test.tsx`:
  - Render KPI cards con valores mock (total_general, total_nexo...)
  - Loading state
  - Render tabla con docentes mock (rol badge, es_nexo badge)
- [x] 6.2 `frontend/src/features/finanzas/__tests__/GrillaSalarialPage.test.tsx`:
  - Render tab Base con datos mock
  - Render tab Plus con datos mock
  - Loading state
- [x] 6.3 `frontend/src/features/finanzas/__tests__/FacturasPage.test.tsx`:
  - Render tabla facturas mock (badge estado pendiente/abonada)
  - Loading state
- [x] 6.4 `frontend/src/features/admin/__tests__/CarrerasPage.test.tsx`:
  - Render tabla con carreras mock
  - Loading state, error+retry
- [x] 6.5 `frontend/src/features/admin/__tests__/UsuariosPage.test.tsx`:
  - Render tabla con usuarios mock (badge estado, chip facturador)
  - Loading state
- [x] 6.6 `frontend/src/features/admin/__tests__/AuditoriaPage.test.tsx`:
  - Render tabla audit_log mock (fecha, accion, actor)
  - Loading state
