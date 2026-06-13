# Proposal: C-29 — Estructura: Programas y Fechas Académicas

## Qué
Dos páginas para ADMIN: **Programas de materias** (`/admin/programas`) y **Fechas Académicas** (`/admin/fechas-academicas`). Ambas requieren permiso `estructura:gestionar`.

## Por qué
El sistema ya tiene el backend completo (C-17). Sin estas páginas el ADMIN no puede cargar el programa de una materia ni registrar las fechas de parciales/coloquios.

## Qué incluye
- Servicios y hooks en `features/admin/`
- ProgramasPage: selección materia+carrera+cohorte → ver/cargar/eliminar programa activo
- FechasAcademicasPage: CRUD completo de fechas (Parcial, TP, Coloquio, Recuperatorio)
- Dos rutas en router.tsx + dos ítems de menú con guard `estructura:gestionar`
