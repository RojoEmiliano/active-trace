# Tasks — c-22-frontend-academico-docente

## T-01 — Tipos TypeScript y schemas Zod
- [x] Crear `features/comision/types/index.ts` con tipos: `AlumnoAtrasado`, `Comunicacion`, `UmbralMateria`, `MetricasDocente`, `ImportarResponse`, `CohorteFilter`
- [x] Schemas Zod para validación de formularios (umbral, selección de actividades)

## T-02 — Services (funciones axios)
- [x] `calificacionesService.ts` — POST multipart `/api/v1/calificaciones/importar`
- [x] `atrasadosService.ts` — GET `/api/v1/analisis/atrasados`
- [x] `comunicacionesService.ts` — GET lista, POST crear, GET estado por id
- [x] `umbralService.ts` — GET y PATCH `/api/v1/umbral/:materiaId`
- [x] `metricasService.ts` — GET `/api/v1/metricas/docente`

## T-03 — Hooks TanStack Query
- [x] `useImportarCalificaciones.ts` — useMutation para POST importar
- [x] `useAtrasados.ts` — useQuery con queryKey `["atrasados", materiaId, cohorteId]`
- [x] `useComunicaciones.ts` — useQuery lista + useMutation POST + useQuery estado
- [x] `useUmbral.ts` — useQuery GET + useMutation PATCH con invalidation
- [x] `useMetricasDocente.ts` — useQuery con queryKey `["metricas", materiaId]`

## T-04 — Componentes UI del módulo
- [x] `FileUploadZone.tsx` — drag-and-drop / input file, max 200 LOC
- [x] `ActividadSelector.tsx` — lista de checkboxes para actividades detectadas
- [x] `AlumnoTable.tsx` — tabla con selección (checkbox por fila)
- [x] `EstadoBadge.tsx` — badge colorizado por estado de comunicación
- [x] `MensajePreview.tsx` — preview read-only de asunto + cuerpo

## T-05 — Pages
- [x] `ImportarCalificacionesPage.tsx` — upload + actividad selector + botón confirmar
- [x] `TablaAtrasadosPage.tsx` — tabla de atrasados + filtros + link a comunicar
- [x] `ComunicarAtrasadosPage.tsx` — selección + preview + envío + tracking
- [x] `MonitorSeguimientoPage.tsx` — KPIs + tabla de últimas calificaciones
- [x] `ConfigUmbralPage.tsx` — formulario RHF+Zod + carga inicial + submit

## T-06 — Integración en Router y Menú
- [x] Agregar 5 rutas lazy en `router.tsx` bajo `/comision/:materiaId/`
- [x] Cada ruta envuelta en `<RequireAuth permission="...">` según spec SC-0x
- [x] Agregar entrada "Comisiones" en `menuConfig.ts` con `requiredPermission: "analisis:ver"`

## T-07 — Tests (Vitest + @testing-library/react)
- [x] `__tests__/ImportarCalificacionesPage.test.tsx` — SC-01 escenarios 1 y 2
- [x] `__tests__/TablaAtrasadosPage.test.tsx` — SC-02 escenarios 1, 2 y 3
- [x] `__tests__/ComunicarAtrasadosPage.test.tsx` — SC-03 escenarios 1 y 3
- [x] `__tests__/MonitorSeguimientoPage.test.tsx` — SC-04 escenarios 1 y 2
- [x] `__tests__/ConfigUmbralPage.test.tsx` — SC-05 escenarios 1, 2 y 4

## T-08 — Type check
- [x] `npm run lint` (tsc --noEmit) pasa sin errores
