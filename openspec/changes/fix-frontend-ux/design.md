## Context

El frontend de activia-trace acumuló seis issues detectados en revisión de código durante los changes C-39 y C-41. Ninguno rompe funcionalidad core, pero todos afectan calidad observable: dead code que viola ADR-004, rutas de menú silenciosamente rotas, un mock de MSW que no intercepta la URL correcta (tests que no prueban nada), páginas sin error state, `window.confirm()` para operaciones irreversibles, y una doble ejecución de `JSON.stringify`. El change es BAJO governance: cero cambios de contrato de API, cero cambios de base de datos.

El patrón de error state ya está establecido en `TablaAtrasadosPage` — los fixes de `AuditoriaPage` y `ColoquiosPage` simplemente replican ese patrón. El patrón de modal de confirmación debe definirse ahora (no existe componente compartido aún).

## Goals / Non-Goals

**Goals:**
- Eliminar `refreshToken()` de `authService.ts` sin romper el flujo de auth (el interceptor en `api.ts` gestiona el refresh completo)
- Corregir las entradas de menú global que apuntan a rutas inexistentes
- Fijar el handler MSW de auditoría para que los tests ejerzan la URL real
- Añadir error state + retry en `AuditoriaPage` y `ColoquiosPage`
- Reemplazar `window.confirm()` con un modal de confirmación accesible para operaciones irreversibles
- Eliminar la doble invocación de `JSON.stringify` en `AuditoriaPage`

**Non-Goals:**
- Implementar las páginas de Ranking y Notas Finales (fuera de scope — esas features son cambios separados)
- Cambiar el design system base o el sistema de tokens de Tailwind
- Modificar contratos de API backend
- Cubrir otros usos de `window.confirm()` o `window.alert()` en el proyecto (solo los referenciados en el scope)

## Decisions

### D-01: Eliminar `refreshToken()` sin reemplazo

**Decisión:** Eliminar la función completa. No crear una función alternativa.

**Rationale:** El interceptor en `api.ts` ya maneja el refresh correctamente vía cookie HttpOnly + request a `/api/v1/auth/refresh`. `refreshToken()` en `authService.ts` recibe el token como parámetro de función, lo que viola ADR-004 (tokens never accesibles desde JS user-land). Ningún consumidor en la codebase llama a esta función directamente — es dead code confirmado.

**Alternativa descartada:** Mantener la función pero marcarla como deprecated → rechazada porque código dead con un comentario sigue violando ADR-004 y confunde a futuros desarrolladores.

### D-02: Entradas de menú → navegación contextual en página de comisión

**Decisión:** Eliminar "Ranking" y "Notas Finales" del menú global `menuConfig.ts`. Agregar botones/links contextuales dentro de `TablaAtrasadosPage` (u otra página de comisión existente) que construyan la URL correcta con los parámetros `cohorteId` y `materiaId` del contexto de la página.

**Rationale:** Las rutas `/comision/:cohorteId/:materiaId/ranking` y `/comision/:cohorteId/:materiaId/notas-finales` requieren parámetros de contexto que el menú global no tiene. Un ítem de menú global sin esos parámetros siempre llevaría a un estado inválido. La navegación contextual (desde dentro de una comisión) es el modelo correcto — el usuario ya tiene el contexto cuando está en esa página.

**Alternativa descartada:** Usar parámetros de query o state del router para navegar desde el menú → rechazada porque crea dependencias temporales entre componentes que no tienen relación padre-hijo.

### D-03: Modal de confirmación compartido `ConfirmModal`

**Decisión:** Crear un componente `ConfirmModal` en `frontend/src/shared/components/ConfirmModal.tsx` con props: `isOpen`, `onClose`, `onConfirm`, `title`, `description`, `confirmLabel` (default: "Confirmar"), `isDestructive` (default: false). Cuando `isDestructive=true`, el botón de confirmación usará clases Tailwind de color rojo.

**Rationale:** Hay al menos dos consumidores (`LiquidacionesPage` y `FacturasPage`). Crear el componente en `shared/components/` permite reutilización sin acoplamiento. La API de props es mínima y cubre el caso de uso.

**Alternativa descartada:** Usar una librería de modales externa → rechazada porque agrega dependencia para un componente simple que puede construirse con ~40 LOC de Tailwind + React state.

### D-04: Fix de handler MSW — URL exacta

**Decisión:** Cambiar la URL en `handlers.ts` de `/api/v1/auditoria` a `/api/v1/auditoria/log`. Verificar que no haya otros handlers afectados por esta URL.

**Rationale:** El handler con URL incorrecta no intercepta las requests reales del servicio de auditoría. Los tests de `AuditoriaPage` pasaban porque la request caía en el fallthrough (MSW no interceptaba, la request fallaba silenciosamente y el componente mostraba estado vacío — que el test asumía como "sin datos"). El fix hace que los tests prueben el flujo real.

### D-05: Error state — replicar patrón `TablaAtrasadosPage`

**Decisión:** Desestructurar `isError` de los hooks en `AuditoriaPage` y `ColoquiosPage`. Renderizar un bloque de error con mensaje genérico y botón "Reintentar" que llame a `refetch()`. Usar las mismas clases Tailwind que `TablaAtrasadosPage` para consistencia visual.

**Rationale:** El patrón ya existe y está probado. Replicarlo mantiene consistencia y no requiere nuevas decisiones de diseño.

## Risks / Trade-offs

- **[Riesgo] Eliminación de `refreshToken()` rompe un consumidor no detectado** → Mitigación: búsqueda global de `refreshToken` en `frontend/src/` antes de eliminar. Si se encuentra uso, reportar antes de proceder.
- **[Trade-off] `ConfirmModal` minimal vs. usar headlessui/radix** → Se elige la implementación propia por simplicidad. Si el proyecto adopta una librería de componentes headless en el futuro, `ConfirmModal` deberá migrarse.
- **[Riesgo] Handler MSW corregido rompe tests que esperaban estado vacío** → Esperable: los tests incorrectos se reescriben para verificar el comportamiento real con datos mock del handler.

## Migration Plan

No hay migración de datos ni cambios de API. El deploy es un reemplazo de código frontend estático. No se requiere rollback especial — un redeploy del bundle anterior restaura el estado previo.
