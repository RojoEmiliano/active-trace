# Tasks — c-23-frontend-coordinacion

## T-01 — Infraestructura de la feature

- [x] 1.1 Crear estructura de directorios `features/coordinacion/{equipos,avisos,tareas,monitor,encuentros,coloquios}/{pages,hooks,services,types}/`
- [x] 1.2 Crear helper `features/coordinacion/__tests__/renderCoordinacionPage.tsx` con sesión de COORDINADOR (permisos: `equipos:ver`, `equipos:asignar`, `avisos:publicar`, `tareas:ver`, `coloquios:ver`, `analisis:ver`, `encuentros:ver`)
- [x] 1.3 Agregar handlers MSW para todos los endpoints nuevos en `src/tests/mocks/handlers.ts`

## T-02 — Tipos y schemas Zod

- [x] 2.1 `features/coordinacion/equipos/types/index.ts` — `AsignacionRead`, `AsignacionMasivaRequest`, `ClonarEquipoRequest`, `VigenciaUpdateRequest`, `EquipoVigenciaResponse`
- [x] 2.2 `features/coordinacion/avisos/types/index.ts` — `AvisoResponse`, `AvisoCreateRequest`, `AckResponse`, `AvisoContadores`; form schema Zod con validación de campos requeridos
- [x] 2.3 `features/coordinacion/tareas/types/index.ts` — `TareaResponse`, `TareaCreateRequest`, `EstadoTarea`, `ComentarioResponse`
- [x] 2.4 `features/coordinacion/monitor/types/index.ts` — `MonitorFiltros` (materia, cohorte, fecha_desde, fecha_hasta, búsqueda)
- [x] 2.5 `features/coordinacion/encuentros/types/index.ts` — `InstanciaEncuentroAdmin`
- [x] 2.6 `features/coordinacion/coloquios/types/index.ts` — `ConvocatoriaOut`, `MetricasColoquios`, `AlumnosImportResult`; form schema Zod para crear convocatoria

## T-03 — Services (funciones axios)

- [x] 3.1 `equipos/services/equiposService.ts` — `getMisAsignaciones`, `getAsignaciones`, `postMasiva`, `postClonar`, `patchVigencia`, `getExportar`
- [x] 3.2 `avisos/services/avisosService.ts` — `getAvisos`, `postAviso`, `putAviso`, `deleteAviso`, `postAck`, `getAcks`
- [x] 3.3 `tareas/services/tareasService.ts` — `getTareas`, `postTarea`, `patchEstado`, `getComentarios`, `postComentario`
- [x] 3.4 `monitor/services/monitorService.ts` — `getMonitor(filtros)` — reutiliza el endpoint de atrasados con parámetros de filtro extendidos
- [x] 3.5 `encuentros/services/encuentrosService.ts` — `getEncuentrosAdmin`
- [x] 3.6 `coloquios/services/coloquiosService.ts` — `getMetricas`, `getConvocatorias`, `postConvocatoria`, `patchConvocatoria`, `deleteConvocatoria`, `postImportarAlumnos`

## T-04 — Hooks TanStack Query

- [x] 4.1 `equipos/hooks/useEquipos.ts` — `useMisAsignaciones`, `useAsignaciones`, `useMasivaAsignacion`, `useClonarEquipo`, `useUpdateVigencia`
- [x] 4.2 `avisos/hooks/useAvisos.ts` — `useAvisos`, `useCreateAviso`, `useUpdateAviso`, `useDeleteAviso`, `useAcks`
- [x] 4.3 `tareas/hooks/useTareas.ts` — `useTareas`, `useCreateTarea`, `useUpdateEstadoTarea`, `useComentarios`, `useAddComentario`
- [x] 4.4 `monitor/hooks/useMonitor.ts` — `useMonitorCoordinacion(filtros)` con queryKey que incluye todos los filtros
- [x] 4.5 `encuentros/hooks/useEncuentrosAdmin.ts` — `useEncuentrosAdmin`
- [x] 4.6 `coloquios/hooks/useColoquios.ts` — `useMetricasColoquios`, `useConvocatorias`, `useCreateConvocatoria`, `useUpdateConvocatoria`, `useDeleteConvocatoria`, `useImportarAlumnos`

## T-05 — Páginas

- [x] 5.1 `equipos/pages/EquiposPage.tsx` — tabla de asignaciones con filtros + botones de acción; incluye vista "mis asignaciones" para docentes
- [x] 5.2 `equipos/pages/AsignacionMasivaPage.tsx` — formulario RHF+Zod para asignación masiva
- [x] 5.3 `equipos/pages/ClonarEquipoPage.tsx` — formulario para clonar equipo entre períodos
- [x] 5.4 `avisos/pages/AvisosPage.tsx` — tabla de avisos + modal/drawer para crear/editar + confirmación de eliminación
- [x] 5.5 `tareas/pages/TareasPage.tsx` — tabla global con filtros de estado y búsqueda + panel lateral de comentarios
- [x] 5.6 `monitor/pages/MonitorPage.tsx` — tabla de monitor con panel de filtros (materia, cohorte, fechas, búsqueda libre) + botón exportar
- [x] 5.7 `encuentros/pages/EncuentrosAdminPage.tsx` — tabla de encuentros del tenant con filtros de estado y materia
- [x] 5.8 `coloquios/pages/ColoquiosPage.tsx` — KPI cards + tabla de convocatorias + modal crear/editar + dialog importar alumnos

## T-06 — Router y Menú

- [x] 6.1 Agregar rutas lazy en `router.tsx` bajo `/coordinacion/`:
  - `/coordinacion/equipos` → `EquiposPage` (`equipos:ver`)
  - `/coordinacion/equipos/masiva` → `AsignacionMasivaPage` (`equipos:asignar`)
  - `/coordinacion/equipos/clonar` → `ClonarEquipoPage` (`equipos:asignar`)
  - `/coordinacion/avisos` → `AvisosPage` (`avisos:publicar`)
  - `/coordinacion/tareas` → `TareasPage` (`tareas:ver`)
  - `/coordinacion/monitor` → `MonitorPage` (`analisis:ver`)
  - `/coordinacion/encuentros` → `EncuentrosAdminPage` (`encuentros:ver`)
  - `/coordinacion/coloquios` → `ColoquiosPage` (`coloquios:ver`)
- [x] 6.2 Agregar entrada "Coordinación" en `menuConfig.ts` con sub-ítems y `requiredPermission: "equipos:ver"`

## T-07 — Tests (Vitest + @testing-library/react)

- [x] 7.1 `equipos/__tests__/EquiposPage.test.tsx` — SC-E1: lista mis asignaciones; SC-E2: estado vacío
- [x] 7.2 `equipos/__tests__/AsignacionMasivaPage.test.tsx` — SC-E3: validación campos requeridos; SC-E4: submit exitoso
- [x] 7.3 `avisos/__tests__/AvisosPage.test.tsx` — SC-A1: lista avisos; SC-A2: crear aviso exitoso; SC-A3: validación campos requeridos
- [x] 7.4 `tareas/__tests__/TareasPage.test.tsx` — SC-T1: lista tareas; SC-T2: filtrar por estado; SC-T3: cambiar estado exitoso
- [x] 7.5 `monitor/__tests__/MonitorPage.test.tsx` — SC-M1: carga inicial; SC-M2: estado vacío; SC-M3: filtrar por materia (client-side)
- [x] 7.6 `coloquios/__tests__/ColoquiosPage.test.tsx` — SC-C1: muestra métricas; SC-C2: lista convocatorias; SC-C3: validación formulario crear

## T-08 — Type check

- [x] 8.1 `npm run lint` (tsc --noEmit) pasa sin errores
