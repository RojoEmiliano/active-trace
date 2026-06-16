## Why

El frontend acumuló seis issues de calidad y UX detectados en revisión de código: dead code que viola ADR-004, rutas de menú rotas, un mock de test con URL incorrecta que enmascara bugs reales, páginas sin manejo de error state, uso de `window.confirm()` para operaciones irreversibles y una doble ejecución de `JSON.stringify` innecesaria. Ninguno cambia lógica de negocio; todos degradan la experiencia del usuario, la confianza en los tests o la mantenibilidad del código.

## What Changes

- **Eliminar** `refreshToken()` de `authService.ts` — función dead code que accede a tokens desde JS en violación de ADR-004 (tokens opacos, gestionados solo por el interceptor en `api.ts`).
- **Eliminar** entradas "Ranking" y "Notas Finales" de `menuConfig.ts` — apuntan a `/comision` que no existe como ruta en `router.tsx`, produciendo clicks silenciosos.
- **Agregar** navegación contextual (botones) desde `TablaAtrasadosPage` u otras páginas de comisión para acceder a ranking y notas finales con los parámetros correctos.
- **Corregir** handler MSW de auditoría en `handlers.ts` — la URL mock usa `/api/v1/auditoria` pero el servicio llama `/api/v1/auditoria/log`, haciendo que los tests pasen sin ejercer el código real.
- **Agregar error state** en `AuditoriaPage.tsx` y `ColoquiosPage.tsx` — actualmente ignoran `isError` de TanStack Query; el usuario ve "sin datos" ante errores 500/403.
- **Reemplazar `window.confirm()`** en `LiquidacionesPage.tsx` y `FacturasPage.tsx` por modal de confirmación del design system con texto de consecuencias y botón destructivo accesible.
- **Extraer variable** `detalleStr` en `AuditoriaPage.tsx` para evitar la doble invocación de `JSON.stringify(log.detalle)`.

## Capabilities

### New Capabilities

Ninguna. Este change no introduce capacidades nuevas.

### Modified Capabilities

- `frontend-shell`: eliminación de entradas de menú global inválidas y adición de navegación contextual en páginas de comisión.
- `frontend-auth`: eliminación de `refreshToken()` que viola el modelo de tokens opaco definido en ADR-004.
- `audit-log`: corrección de URL en mock MSW y adición de error state en `AuditoriaPage`.
- `coloquios-convocatorias`: adición de error state en `ColoquiosPage`.

## Impact

- `frontend/src/features/auth/services/authService.ts` — eliminar función `refreshToken()` (línea 44 aprox.)
- `frontend/src/shared/config/menuConfig.ts` — eliminar entradas de menú (líneas 88-97 aprox.)
- `frontend/src/features/comisiones/pages/TablaAtrasadosPage.tsx` (u otra página de comisión) — agregar botones contextuales para ranking y notas finales
- `frontend/src/mocks/handlers.ts` — corregir URL de handler de auditoría (línea 743 aprox.) de `/api/v1/auditoria` a `/api/v1/auditoria/log`
- `frontend/src/features/auditoria/pages/AuditoriaPage.tsx` — agregar error state (línea 19, 105-106)
- `frontend/src/features/coloquios/pages/ColoquiosPage.tsx` — agregar error state (línea 17)
- `frontend/src/features/liquidaciones/pages/LiquidacionesPage.tsx` — reemplazar `window.confirm()` (línea 35)
- `frontend/src/features/facturas/pages/FacturasPage.tsx` — reemplazar `window.confirm()` (líneas 47, 53)
- Sin cambios en backend ni en base de datos.
- Sin cambios en contratos de API.
- Dependencias: C-41 (`jwt-storage-y-csrf`) [x], C-39 (`frontend-coloquios-alumno`) [x]
