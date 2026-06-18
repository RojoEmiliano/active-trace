# Proposal: role-permissions-audit

## Qué

Auditoría y corrección de permisos por rol + gating de UI en los módulos de comisión.
Detectados durante revisión manual rol por rol (NEXO → PROFESOR → COORDINADOR → TUTOR).

## Por qué

El seed de development asignó permisos incorrectos a TUTOR y COORDINADOR que:
- Exponían datos que no deberían ver (TUTOR veía **todas** las guardias del tenant)
- Mostraban módulos vacíos sin valor (COORDINADOR veía Auditoría, siempre vacía por scope D-03)
- Presentaban botones de acción que tiraban 403 al hacer click (Config. umbral, Comunicar, Importar)

El frontend no chequeaba permisos antes de renderizar botones dentro del hub de comisión ni
en la tabla de atrasados, asumiendo que cualquier docente con `atrasados:ver` podía también
comunicar, importar y configurar umbrales.

## Alcance

### Backend — migraciones de permisos

| Migración | Cambio |
|-----------|--------|
| 031 — `coordinador_quitar_auditoria_ver` | Soft-delete de `auditoria:ver` para COORDINADOR. El scope D-03 filtra por `materia_id`; eventos globales (AUTH_LOGIN, etc.) tienen `materia_id = NULL` → panel siempre vacío. |
| 032 — `tutor_quitar_guardias_ver` | Soft-delete de `guardias:ver` para TUTOR. Este permiso es exclusivo de COORDINADOR/ADMIN. TUTOR tiene solo `guardias:registrar`, que el backend ya scopea a sus propias guardias. |

### Frontend — gating de botones por permiso

| Componente | Cambio |
|-----------|--------|
| `ComisionHubPage.tsx` | Botones "Importar calificaciones" y "Config. umbral" solo si `calificaciones:importar`. "Comunicar atrasos" solo si `comunicacion:enviar`. |
| `TablaAtrasadosPage.tsx` | Botón "Comunicar (N)" solo si `comunicacion:enviar`. |
| `AlumnoTable.tsx` | Nueva prop `selectable` (default `true`). Cuando `false`, oculta columna de checkboxes y desactiva click en filas. |

### Seed — datos de test para TUTOR

Insertada asignación de Fernando Díaz (TUTOR) con materia "Programación Avanzada",
cohorte "2026-S1", carrera "Ingeniería en Sistemas de Información" para que Mis Comisiones
y Monitor muestren datos reales en lugar de pantalla vacía.

## Criterios de aceptación

- TUTOR ve sus propias guardias con subtítulo "Tus guardias de atención a alumnos"
- COORDINADOR no tiene el ítem Auditoría en el menú
- TUTOR en Mis Comisiones ve: Alumnos atrasados, Monitor, Ranking, Notas finales — sin Importar, Comunicar ni Config. umbral
- TUTOR en Alumnos atrasados ve la lista sin checkboxes ni botón Comunicar
- PROFESOR y COORDINADOR no pierden ninguna funcionalidad existente
