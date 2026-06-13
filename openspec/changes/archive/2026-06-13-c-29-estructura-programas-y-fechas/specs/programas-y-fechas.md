# Spec: Programas y Fechas Académicas

## SC-01: Ver programa activo
- DADO materia + carrera + cohorte seleccionados
- CUANDO hay programa activo
- ENTONCES se muestra título, URL y fecha de carga

## SC-02: Cargar nuevo programa
- POST crea o reemplaza (upsert lógico en backend)
- ENTONCES el programa anterior desaparece y se muestra el nuevo

## SC-03: Crear fecha académica
- POST con materia, cohorte, tipo, numero, fecha, titulo
- ENTONCES aparece en la tabla con estado vigente

## SC-04: Editar fecha (solo campos editables)
- PATCH acepta fecha, titulo, descripcion, periodo
- ENTONCES la fila se actualiza sin recargar la lista completa

## SC-05: Eliminar (soft delete)
- DELETE → fila desaparece de la lista
