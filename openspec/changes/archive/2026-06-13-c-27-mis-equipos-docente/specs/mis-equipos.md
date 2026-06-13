# Spec: Mis Equipos — vista docente

## Escenarios de aceptación

### SC-01: Docente con asignaciones vigentes
- DADO un usuario PROFESOR con 2 asignaciones (una vigente, una vencida)
- CUANDO accede a `/mis-equipos`
- ENTONCES ve las 2 asignaciones en la tabla con el estado correspondiente (badge verde/gris)

### SC-02: Filtro "Solo vigentes"
- DADO el docente del SC-01 con toggle "Solo vigentes" activado
- ENTONCES solo ve la asignación vigente

### SC-03: Sin asignaciones
- DADO un usuario autenticado sin asignaciones
- CUANDO accede a `/mis-equipos`
- ENTONCES ve el estado vacío "No tenés asignaciones."

### SC-04: Acceso desde menú
- DADO un usuario con permiso `equipos:ver-propios`
- ENTONCES ve la entrada "Mis Equipos" en el menú lateral

### SC-05: ALUMNO y FINANZAS no ven el menú
- DADO un usuario ALUMNO o FINANZAS (sin permiso `equipos:ver-propios`)
- ENTONCES NO aparece "Mis Equipos" en el menú
