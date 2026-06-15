# Proposal: frontend-ranking-y-notas-finales

**Change**: `frontend-ranking-y-notas-finales`
**Type**: feat
**Governance**: BAJO
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

Los endpoints `GET /api/v1/analisis/ranking` y `GET /api/v1/analisis/notas-finales` están implementados y documentados en `backend/app/api/v1/routers/analisis.py`. Ambos requieren el permiso `atrasados:ver` (asignado a TUTOR, PROFESOR, COORDINADOR, ADMIN). Sin embargo, la SPA no tiene ninguna página que consuma estos endpoints. El COORDINADOR y el PROFESOR no tienen forma de acceder desde la interfaz al ranking de alumnos de una cohorte ni a las notas finales exportables.

El ranking (RN-09) es un flujo de consulta frecuente para el COORDINADOR: permite identificar el posicionamiento relativo de los alumnos en una materia y detectar quiénes acumulan más actividades aprobadas. Las notas finales son el insumo para actas de cierre de materia y son exportables a CSV para su uso en sistemas externos.

Este change crea las páginas `RankingPage` y `NotasFinalesPage` dentro del módulo `features/comision`, siguiendo los patrones existentes del módulo (hook TanStack Query + service Axios + tipos TypeScript). También agrega las entradas de menú y las rutas correspondientes.

**Success looks like**:
- `/comision/:cohorteId/:materiaId/ranking` carga y muestra una tabla con posición, alumno y calificación promedio de cada alumno.
- `/comision/:cohorteId/:materiaId/notas-finales` carga una tabla con las notas finales y tiene un botón "Exportar CSV" que dispara la descarga.
- Ambas páginas muestran estado de carga (skeleton o spinner) mientras el request está en vuelo.
- Usuarios sin `atrasados:ver` no ven las entradas en el menú.
- Los servicios, hooks y tipos están tipados sin `any`.

---

## 2. Scope

### Commit 1: `feat(ui): analisisService — funciones getRanking y getNotasFinales`
- `frontend/src/features/comision/services/analisisService.ts` — NUEVO archivo con funciones:
  - `getRanking(params: { cohorteId: string; materiaId: string }): Promise<RankingItem[]>`
  - `getNotasFinales(params: { cohorteId: string; materiaId: string }): Promise<NotaFinal[]>`
  - `getNotasFinalesCSV(params: { cohorteId: string; materiaId: string }): Promise<Blob>` — llama al endpoint con `?formato=csv` y devuelve un Blob para trigger de descarga

### Commit 2: `feat(ui): tipos para analisis (ranking, notas finales)`
- `frontend/src/features/comision/types/index.ts` — agregar (no reemplazar) las interfaces:
  - `RankingItem { entrada_padron_id: string; nombre: string; apellidos: string; actividades_aprobadas: number; nota_promedio: number | null; posicion: number }`
  - `NotaFinal { entrada_padron_id: string; nombre: string; apellidos: string; actividades: string[]; nota_promedio: number | null; aprobado_final: boolean }`

### Commit 3: `feat(ui): hooks useRanking y useNotasFinales`
- `frontend/src/features/comision/hooks/useAnalisis.ts` — NUEVO archivo:
  - `useRanking(cohorteId: string, materiaId: string)` — TanStack Query, `queryKey: ['ranking', cohorteId, materiaId]`
  - `useNotasFinales(cohorteId: string, materiaId: string)` — TanStack Query, `queryKey: ['notas-finales', cohorteId, materiaId]`

### Commit 4: `feat(ui): páginas RankingPage y NotasFinalesPage`
- `frontend/src/features/comision/pages/RankingPage.tsx` — tabla con columnas: Posición, Apellido y Nombre, Actividades Aprobadas, Promedio. Usa `useRanking()`.
- `frontend/src/features/comision/pages/NotasFinalesPage.tsx` — tabla con columnas: Apellido y Nombre, Actividades, Promedio, Estado Final. Botón "Exportar CSV" usa `getNotasFinalesCSV()` y crea un `<a>` temporal para trigger de descarga. Usa `useNotasFinales()`.

### Commit 5: `feat(ui): rutas y menú para ranking y notas finales`
- `frontend/src/app/router.tsx` — agregar rutas `/comision/:cohorteId/:materiaId/ranking` y `/comision/:cohorteId/:materiaId/notas-finales`
- `frontend/src/app/menuConfig.ts` — agregar entradas bajo el grupo "Análisis" (o en el menú de navegación de comisión si existe navegación en contexto)

---

## 3. Out of Scope

- Modificar los endpoints de backend — ya existen y funcionan.
- Paginación server-side en el frontend — el backend devuelve la lista completa; paginación client-side con filtros en tabla puede hacerse en iteración posterior.
- Diseño del selector de materia/cohorte antes de cargar el ranking — los IDs se toman de los params de ruta; el flujo de navegación hacia estas páginas existe en el módulo de comisión.
- Tests E2E de frontend.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| El permiso `atrasados:ver` puede no estar asignado al rol PROFESOR en algunos tenants | La página muestra un error 403 manejado; el menú filtra por permiso `atrasados:ver` — si el usuario no lo tiene, no ve la entrada |
| La descarga CSV requiere que el browser maneje un Blob correctamente | Usar el patrón estándar `URL.createObjectURL(blob)` + `<a>.click()` + `URL.revokeObjectURL()` que ya usa el frontend para otras descargas |
| Los parámetros `cohorteId` y `materiaId` en la URL son strings y pueden ser inválidos | El hook propaga el error de red (404/422 del backend) al estado de error de TanStack Query; la página muestra mensaje de error |
