# Tasks: frontend-ranking-y-notas-finales

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~250 frontend (TS + TSX) |
| Suggested split | Single PR (5 commits atómicos) |

---

## Phase 1: Tipos TypeScript

- [ ] 1.1 Leer `frontend/src/features/comision/types/index.ts` completo para entender las interfaces existentes y no pisar nada
- [ ] 1.2 Agregar interfaces `RankingItem` y `NotaFinal` al final del archivo (sin reemplazar las interfaces existentes)
- [ ] 1.3 Verificar que `npx tsc --noEmit` no reporta errores después de agregar los tipos

## Phase 2: Service

- [ ] 2.1 Leer `frontend/src/features/comision/services/atrasadosService.ts` para copiar el patrón de llamada a `apiClient`
- [ ] 2.2 Crear `frontend/src/features/comision/services/analisisService.ts` con las funciones `getRanking`, `getNotasFinales` y `getNotasFinalesCSV`
- [ ] 2.3 Verificar que los `params` del query string usan snake_case (`cohorte_id`, `materia_id`) para coincidir con los parámetros FastAPI
- [ ] 2.4 Para `getNotasFinalesCSV`: usar `responseType: "blob"` en la config de Axios para que el response sea un `Blob` y no intente parsear JSON

## Phase 3: Hooks TanStack Query

- [ ] 3.1 Leer `frontend/src/features/comision/hooks/useAtrasados.ts` para copiar el patrón de `useQuery`
- [ ] 3.2 Crear `frontend/src/features/comision/hooks/useAnalisis.ts` con `useRanking(cohorteId, materiaId)` y `useNotasFinales(cohorteId, materiaId)`
- [ ] 3.3 Agregar `enabled: Boolean(cohorteId && materiaId)` en ambos hooks para evitar requests con IDs vacíos

## Phase 4: Páginas

- [ ] 4.1 Leer `frontend/src/features/comision/pages/` para ver si existe una página de referencia en el módulo (patrón de loading/error/tabla)
- [ ] 4.2 Crear `frontend/src/features/comision/pages/RankingPage.tsx`:
  - Parámetros de ruta: `cohorteId` y `materiaId` via `useParams()`
  - Estado de carga: spinner o skeleton de tabla
  - Estado de error: mensaje con el texto del error
  - Tabla: columnas Posición | Apellido y Nombre | Actividades Aprobadas | Promedio
  - Sin `any`, sin class components, <200 LOC
- [ ] 4.3 Crear `frontend/src/features/comision/pages/NotasFinalesPage.tsx`:
  - Parámetros de ruta: `cohorteId` y `materiaId` via `useParams()`
  - Estado de carga y error igual que RankingPage
  - Tabla: columnas Apellido y Nombre | Actividades (lista separada por coma) | Promedio | Estado Final (Aprobado/Pendiente)
  - Botón "Exportar CSV": llama `getNotasFinalesCSV()` y dispara descarga via `URL.createObjectURL`
  - Sin `any`, sin class components, <200 LOC

## Phase 5: Rutas y menú

- [ ] 5.1 Leer `frontend/src/app/router.tsx` para ubicar el grupo de rutas de comisión y entender el layout existente
- [ ] 5.2 Agregar rutas `/comision/:cohorteId/:materiaId/ranking` y `/comision/:cohorteId/:materiaId/notas-finales` en el router, apuntando a los componentes de página nuevos
- [ ] 5.3 Leer `frontend/src/app/menuConfig.ts` para entender el formato de entradas de menú existentes
- [ ] 5.4 Agregar entradas de menú "Ranking" y "Notas Finales" con `requiredPermission: "atrasados:ver"`

## Verification

- [ ] V1 `cd frontend && npx tsc --noEmit` sin errores de tipo
- [ ] V2 `npm run lint` (o equivalente del proyecto) sin errores en los archivos nuevos
- [ ] V3 Con usuario con permiso `atrasados:ver`: navegar a `/comision/<cohorteId>/<materiaId>/ranking` — tabla visible con datos
- [ ] V4 Con usuario con permiso `atrasados:ver`: navegar a `/comision/<cohorteId>/<materiaId>/notas-finales` — tabla visible; botón "Exportar CSV" descarga un archivo `.csv`
- [ ] V5 Con usuario SIN permiso `atrasados:ver`: las entradas de menú no son visibles
- [ ] V6 Con `materiaId` inválido (UUID que no existe): la página muestra un mensaje de error, no un crash de JS
