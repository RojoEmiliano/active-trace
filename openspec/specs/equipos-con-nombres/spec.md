# Spec: equipos-con-nombres

## Descripción

El endpoint `GET /api/v1/equipos/` resuelve y devuelve los nombres de docente, rol y materia en la respuesta, eliminando la necesidad de lookups secundarios en el cliente.

## Comportamiento esperado

- La respuesta incluye `usuario_nombre`, `usuario_apellidos`, `rol_nombre`, `materia_nombre` (nullable).
- Los UUIDs (`usuario_id`, `rol_id`, `materia_id`) se conservan en la respuesta para referencias.
- Si el usuario no tiene `nombre`/`apellidos` cargados, los campos devuelven string vacío `""`.
- Si la asignación no tiene `materia_id`, `materia_nombre` es `null`.

## Schema de respuesta (AsignacionConNombres)

```json
{
  "id": "uuid",
  "tenant_id": "uuid",
  "usuario_id": "uuid",
  "usuario_nombre": "string",
  "usuario_apellidos": "string",
  "rol_id": "uuid",
  "rol_nombre": "string",
  "desde": "date",
  "hasta": "date | null",
  "materia_id": "uuid | null",
  "materia_nombre": "string | null",
  "carrera_id": "uuid | null",
  "cohorte_id": "uuid | null",
  "comisiones": ["string"],
  "responsable_id": "uuid | null",
  "estado_vigencia": "string",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```
