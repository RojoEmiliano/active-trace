## ADDED Requirements

### Requirement: Monitor general de actividades (coordinación/admin)
El sistema SHALL proveer una vista transversal de todos los alumnos del tenant con su estado de actividades, filtrable por materia, comisión, regional, alumno y estado de actividad (F2.7). Requiere permiso `atrasados:ver` y roles COORDINADOR o ADMIN.

#### Scenario: Monitor general retorna alumnos del tenant con filtros vacíos
- **WHEN** se solicita `GET /api/monitores/general` sin filtros adicionales con rol COORDINADOR o ADMIN
- **THEN** el sistema retorna el listado de todos los alumnos del tenant con su estado de actividades

#### Scenario: Filtro por materia reduce el listado
- **WHEN** se solicita `GET /api/monitores/general?materia_id=<id>`
- **THEN** el sistema retorna solo los alumnos con actividades en esa materia

#### Scenario: Rol no autorizado retorna 403
- **WHEN** se solicita `GET /api/monitores/general` con rol TUTOR o PROFESOR
- **THEN** el sistema responde 403 Forbidden (vista solo para COORDINADOR/ADMIN)

---

### Requirement: Monitor de seguimiento tutor/profesor
El sistema SHALL proveer una vista filtrable del estado de actividades de los alumnos asignados al usuario autenticado (F2.8). Filtros: alumno, correo, comisión, regional, actividad, mínimo de actividad cumplida. Requiere permiso `atrasados:ver`.

#### Scenario: Tutor ve solo sus alumnos asignados
- **WHEN** un TUTOR solicita `GET /api/monitores/seguimiento`
- **THEN** el sistema retorna únicamente los alumnos cuyo TUTOR asignado es el usuario en sesión

#### Scenario: Profesor ve sus comisiones
- **WHEN** un PROFESOR solicita `GET /api/monitores/seguimiento`
- **THEN** el sistema retorna los alumnos de las materias/comisiones donde el usuario tiene asignación vigente

#### Scenario: Filtro por mínimo de actividades cumplidas
- **WHEN** se solicita `GET /api/monitores/seguimiento?min_actividades=3`
- **THEN** el sistema retorna solo alumnos con al menos 3 actividades aprobadas

---

### Requirement: Monitor coordinación con rango de fechas (F2.9)
El sistema SHALL extender el monitor de seguimiento para COORDINADOR/ADMIN con un filtro adicional de rango de fechas que acota el período de análisis.

#### Scenario: Rango de fechas filtra actividades del período
- **WHEN** se solicita `GET /api/monitores/seguimiento?fecha_desde=YYYY-MM-DD&fecha_hasta=YYYY-MM-DD` con rol COORDINADOR
- **THEN** el sistema retorna el estado de actividades considerando solo las calificaciones registradas en ese rango de fechas

#### Scenario: Rango de fechas ignorado para rol TUTOR/PROFESOR
- **WHEN** se solicita `GET /api/monitores/seguimiento?fecha_desde=...&fecha_hasta=...` con rol TUTOR o PROFESOR
- **THEN** los parámetros de fechas son ignorados silenciosamente (filtro exclusivo de COORDINADOR/ADMIN)
