## Context

C-22 estableció los patrones del frontend: feature-based modules bajo `features/`, hooks TanStack Query en `services/`, tipos Zod en `types/index.ts`, helper `renderComisionPage` para tests, y MSW para mocks. C-23 extiende la SPA para el rol COORDINADOR/ADMIN, consumiendo los backends de C-08, C-13, C-14, C-15, C-16 y C-17, todos completos y estables.

El rol COORDINADOR necesita vistas transversales (todos los equipos, todas las tareas, todos los encuentros del tenant), mientras que el PROFESOR opera sobre su propia comisión. Esta diferencia es el eje de la mayoría de las decisiones de diseño.

## Goals / Non-Goals

**Goals:**
- Implementar las 6 features del COORDINADOR con páginas, hooks, servicios y tests
- Reutilizar componentes de C-22 donde sea posible (EstadoBadge, AlumnoTable)
- Mantener los mismos patrones de C-22 para consistencia y velocidad

**Non-Goals:**
- No refactorizar C-22 ni mover componentes compartidos a un directorio `shared/ui/`
- No implementar la vista de ALUMNO (reservas de coloquio) — fuera del scope
- No implementar liquidaciones (C-24, bloqueado por C-18)

## Decisions

### D-01 — Estructura de directorios: feature folder única `coordinacion`
`features/coordinacion/` con sub-directorios por dominio:
```
features/coordinacion/
  equipos/    pages/ hooks/ services/ types/
  avisos/     pages/ hooks/ services/ types/
  tareas/     pages/ hooks/ services/ types/
  monitor/    pages/ hooks/ services/ types/
  encuentros/ pages/ hooks/ services/ types/
  coloquios/  pages/ hooks/ services/ types/
```
**Alternativa descartada**: una feature por dominio en primer nivel (`features/equipos/`, `features/avisos/`, etc.). Se descarta porque todos los dominios son exclusivos del COORDINADOR y agruparlos facilita el guard de permisos en el router y el menú.

### D-02 — Ruta raíz `/coordinacion/*`
El router lazy-carga todo el sub-árbol:
```
/coordinacion/equipos          → EquiposPage
/coordinacion/equipos/masiva   → AsignacionMasivaPage
/coordinacion/equipos/clonar   → ClonarEquipoPage
/coordinacion/avisos           → AvisosPage
/coordinacion/tareas           → TareasPage
/coordinacion/monitor          → MonitorPage
/coordinacion/encuentros       → EncuentrosAdminPage
/coordinacion/coloquios        → ColoquiosPage
```
Cada ruta envuelta en `<RequireAuth permission="equipos:ver">` (o el permiso específico del módulo).

### D-03 — Componentes compartidos: importar de C-22, no duplicar
`EstadoBadge` y `AlumnoTable` de `features/comision/components/` se importan directamente. Si en el futuro se necesita generalizar, ese refactor es un change separado.

### D-04 — Filtros de panel: estado local con `useState`, no URL params
Los filtros de equipos, tareas y monitor usan `useState` por simplicidad. Sin persistencia en URL.
**Alternativa descartada**: `useSearchParams` para filtros persistentes en URL. Agrega complejidad sin un requerimiento explícito de "compartir URL filtrada".

### D-05 — Export de equipos: descarga directa desde URL del endpoint
`GET /api/v1/equipos/exportar` devuelve un archivo. Se abre en nueva pestaña via `window.open(url)` con el token en query param, o se usa `<a href>` con el token. No se bufferea en memoria.
**Alternativa descartada**: Axios blob + URL.createObjectURL. Más complejo sin beneficio real para un export ocasional.

### D-06 — Tests: helper `renderCoordinacionPage` análogo al de C-22
Para evitar duplicar el setup de `QueryClient + SessionContext + MemoryRouter + Routes`, se crea un helper similar a `renderComisionPage` con sesión de COORDINADOR (permisos: `equipos:ver`, `equipos:asignar`, `avisos:publicar`, `tareas:ver`, `coloquios:ver`).

## Risks / Trade-offs

- **[Riesgo] Cantidad de endpoints** → El COORDINADOR necesita más datos simultáneos que el PROFESOR. Mitigación: TanStack Query maneja caché y deduplicación; cada página solo carga lo que necesita.
- **[Trade-off] Componentes duplicados** → `EstadoBadge` importado de `features/comision/` crea acoplamiento. Aceptado: la refactorización a `shared/ui/` es trivial y puede hacerse en C-24 si se necesita.
- **[Riesgo] Permisos granulares** → Cada sub-feature tiene su propio permiso. Si el guard `RequireAuth` no recibe el permiso correcto, el usuario aterriza en 403. Mitigación: documentar los permisos requeridos por ruta en `router.tsx` como comentarios.
