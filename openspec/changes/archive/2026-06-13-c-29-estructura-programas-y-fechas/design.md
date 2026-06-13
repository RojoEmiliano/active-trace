# Design: C-29 — Estructura: Programas y Fechas Académicas

## Servicios
- `features/admin/services/programasService.ts` — GET/POST/DELETE `/api/v1/programas`
- `features/admin/services/fechasAcademicasService.ts` — GET/POST/PATCH/DELETE `/api/v1/fechas-academicas`

## Hooks (agregados a useAdmin.ts)
- `usePrograma(params)` — enabled cuando materia_id + carrera_id + cohorte_id definidos
- `useCreatePrograma()`, `useDeletePrograma()`
- `useFechasAcademicas(params)` — lista con filtros opcionales
- `useCreateFecha()`, `useUpdateFecha()`, `useDeleteFecha()`

## ProgramasPage
- Selectores (materia, carrera, cohorte) → botón Consultar
- Si existe programa: muestra título, referencia, fecha de carga + botón Eliminar
- Si no existe: formulario inline para cargar (título + URL del documento)
- Guard: `estructura:gestionar`

## FechasAcademicasPage
- Filtros: materia, cohorte, tipo, periodo (opcionales)
- Tabla: tipo | número | título | fecha | periodo | acciones (editar/eliminar)
- Formulario crear: materia, cohorte, tipo (select), numero, fecha, titulo, descripcion, periodo
- Edición inline: solo fecha, titulo, descripcion, periodo (los identificadores son inmutables)
- Guard: `estructura:gestionar`

## TipoFechaAcademica
Valores hardcodeados en frontend: Parcial, TP, Coloquio, Recuperatorio
