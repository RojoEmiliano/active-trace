# Proposal: C-27 — Mis Equipos (vista docente)

## Qué
Página **Mis Equipos** que permite a docentes (PROFESOR, TUTOR, NEXO) y coordinadores/admin ver sus propias asignaciones vigentes o históricas. Accesible desde el menú lateral para todo rol que tenga el nuevo permiso `equipos:ver-propios`.

## Por qué
Sin esta página, un PROFESOR que se loguea solo ve el Dashboard vacío. No tiene forma de saber a qué materia/cohorte está asignado ni con qué rol. Es la primera cosa que un docente necesita ver al entrar al sistema.

## Qué incluye
1. **Migración 016** — agrega permiso `equipos:ver-propios` al catálogo RBAC y lo asigna a TUTOR, PROFESOR, NEXO, COORDINADOR, ADMIN.
2. **MisEquiposPage.tsx** — vista read-only de las propias asignaciones, filtrable por vigentes.
3. **Router** — nueva ruta `/mis-equipos` guardada con `equipos:ver-propios`.
4. **Menu** — entrada "Mis Equipos" visible a quienes tengan `equipos:ver-propios`.

## Qué NO incluye
- Edición de asignaciones (eso es responsabilidad del COORDINADOR en Equipos Docentes).
- Paginación (un docente tiene a lo sumo decenas de asignaciones).
