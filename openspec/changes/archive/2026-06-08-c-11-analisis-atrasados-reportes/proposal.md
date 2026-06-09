## Why

Con calificaciones y umbrales cargados (C-10), el sistema tiene los datos necesarios para generar valor: detectar qué alumnos están en riesgo académico, qué actividades quedan sin corregir, y proveer vistas de seguimiento por rol. Sin este change, los datos importados quedan dormidos — no hay análisis ni superficie de observabilidad para PROFESOR, TUTOR, COORDINADOR ni ADMIN.

## What Changes

- Endpoint `GET /api/analisis/atrasados` — cómputo de alumnos atrasados por materia/comisión (RN-06: actividades faltantes o nota < umbral).
- Endpoint `GET /api/analisis/ranking` — ranking de alumnos por actividades aprobadas (RN-09: solo incluye alumnos con ≥1 aprobada).
- Endpoint `GET /api/analisis/reporte` — métricas consolidadas por materia (totales, tendencias, aprobaciones).
- Endpoint `GET /api/analisis/notas-finales` — agrupación de actividades y nota final por alumno, exportable.
- Endpoint `GET /api/analisis/tps-sin-corregir` — cruza reporte de finalización LMS con calificaciones; solo actividades de escala textual (RN-07, RN-08). Exportable como archivo.
- Endpoints `GET /api/monitores/general`, `/api/monitores/seguimiento` — vistas del estado de actividades del tenant (F2.7) y del docente/tutor (F2.8); la vista coordinación/admin (F2.9) extiende F2.8 con filtro de rango de fechas.
- Guard `atrasados:ver` en todos los endpoints del módulo.
- Sin modelos nuevos — todo el cómputo es sobre `Calificacion` y `UmbralMateria` existentes.

## Capabilities

### New Capabilities

- `analisis-atrasados`: Cómputo de alumnos atrasados, ranking de actividades aprobadas, reportes rápidos por materia, notas finales agrupadas y exportación de TPs sin corregir (F2.2–F2.6, RN-06–RN-09).
- `monitores-seguimiento`: Vistas de monitoreo del estado académico por rol — general (coordinación/admin, F2.7), seguimiento individual (tutor/profesor, F2.8) y coordinación con rango de fechas (F2.9).

### Modified Capabilities

*(ninguna — no hay cambios de requisitos en specs existentes)*

## Impact

- **Lógica de negocio**: toda en Services; repositories aportan datos crudos; cálculo de "atrasado", ranking y nota final son responsabilidad del Service layer.
- **Modelos afectados (lectura)**: `Calificacion`, `UmbralMateria`, `EntradaPadron`, `Asignacion`, `Materia`, `Cohorte`.
- **No hay migraciones** — este change no agrega tablas.
- **Permiso nuevo**: `atrasados:ver` debe existir en el catálogo RBAC (seed o migración de datos). Roles: TUTOR, PROFESOR, COORDINADOR, ADMIN.
- **Desbloquea**: C-12 `comunicaciones-cola-worker` — que consume la lista de alumnos atrasados como origen de destinatarios.
