# Spec: Guardias

## SC-01: TUTOR registra guardia
- POST con materia, fecha_hora, duracion_minutos → 201
- ENTONCES aparece en la tabla de guardias propias

## SC-02: TUTOR solo ve sus propias guardias
- La lista devuelta está filtrada por su asignacion_id (backend scoping)

## SC-03: COORDINADOR ve todas las guardias
- Con permiso guardias:ver → ve guardias de todos los docentes del tenant

## SC-04: guardias:ver no existente resuelto
- Migración 017 aplica y el endpoint /export ya no devuelve 403
