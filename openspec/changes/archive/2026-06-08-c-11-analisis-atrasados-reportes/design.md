## Context

C-11 agrega la capa de análisis sobre los datos cargados por C-09 y C-10. No hay modelos nuevos: todo el cómputo ocurre en Services leyendo `Calificacion`, `UmbralMateria`, `EntradaPadron` y `Asignacion`. El permiso `atrasados:ver` necesita existir en el seed RBAC antes de que los endpoints puedan funcionar.

Stack existente: FastAPI async, SQLAlchemy 2.0 async, repositories con scope de tenant obligatorio, guard `require_permission`.

## Goals / Non-Goals

**Goals:**
- Exponer los endpoints de análisis, ranking, reportes y monitores bajo `/api/analisis/*` y `/api/monitores/*`.
- Mantener toda la lógica de cómputo (quién está atrasado, cómo se calcula el ranking, etc.) en Services — nunca en Routers ni en SQL directo de Services.
- Que los repositories devuelvan datos crudos; el Service computa y devuelve DTOs.
- Exportaciones (notas finales, TPs sin corregir) como respuestas con `Content-Disposition: attachment`.

**Non-Goals:**
- No agregar tablas ni migraciones de schema.
- No implementar notificaciones push ni WebSocket (eso es C-12).
- No implementar la vista frontend (eso es C-22).

## Decisions

### D1: Cómputo en memoria vs. SQL aggregations

**Decisión**: cómputo en Services con datos traídos por repositories, no SQL agregado complejo.

**Rationale**: Las reglas de negocio (RN-06, RN-09) son lo suficientemente simples para aplicarse en Python sobre listas de `Calificacion` filtradas. Escribir SQL agregado complejo en repositories viola el contrato de que los Services hacen la lógica. La cantidad de alumnos por comisión (decenas a pocos cientos) no justifica optimización prematura.

**Alternativa descartada**: CTEs en SQL para calcular atrasados directamente en DB — más rápido pero acopla reglas de negocio al SQL, difícil de testear.

### D2: Permiso único `atrasados:ver` para todos los endpoints

**Decisión**: un solo permiso para leer análisis; la segmentación por rol (tutor ve sus alumnos, coord ve todos) se resuelve en el Service a partir de los datos de `Asignacion` del usuario en sesión.

**Rationale**: RBAC modulo:accion define el acceso al endpoint; el filtrado de datos es lógica de negocio, no de permisos. Un permiso por vista sería granularidad innecesaria.

### D3: Export como streaming response

**Decisión**: los endpoints de exportación devuelven `StreamingResponse` con CSV generado en memoria para lotes pequeños (≤ miles de filas).

**Rationale**: la exportación de TPs sin corregir y notas finales es acotada por materia/cohorte. No justifica jobs async (eso sería necesario si exportáramos el tenant completo).

### D4: Permiso `atrasados:ver` — seed en migración de datos

**Decisión**: agregar `atrasados:ver` al seed existente en la migración de datos de `Permiso` (misma migración que el seed RBAC de C-04, o una migración de datos nueva si la anterior ya fue desplegada).

**Rationale**: no requiere cambio de schema — es un INSERT a la tabla `permiso`. Roles con este permiso: TUTOR, PROFESOR, COORDINADOR, ADMIN.

## Risks / Trade-offs

- **[Riesgo] Performance en tenants con muchos alumnos**: el cómputo en memoria puede ser lento si hay miles de `Calificacion` por materia. → Mitigación: filtrar siempre por `materia_id` + `cohorte_id` en el repository antes de traer datos; nunca cargar calificaciones de todo el tenant.
- **[Riesgo] RN-08 mal aplicado**: excluir actividades numéricas del reporte de TPs sin corregir puede confundir al usuario. → Mitigación: documentar claramente en el response que solo aplica a escala textual; el spec lo establece como MUST.
- **[Trade-off] Monitor general sin paginación server-side en MVP**: la vista F2.7 devuelve todos los alumnos. → Aceptable para MVP; si escala se agrega cursor pagination en una iteración posterior.
