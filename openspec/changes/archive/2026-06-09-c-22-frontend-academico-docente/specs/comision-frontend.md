# Spec — Módulo Frontend Comisión (Docente)

## Capacidad: comision-frontend

### SC-01 — ImportarCalificaciones

**Actor**: PROFESOR con permiso `calificaciones:importar`

**Escenarios:**

1. **Happy path — upload exitoso**
   - DADO un archivo xlsx/csv válido
   - CUANDO el usuario lo sube
   - ENTONCES el sistema llama POST `/api/v1/calificaciones/importar`
   - Y muestra la lista de actividades detectadas para selección
   - Y habilita el botón "Confirmar importación" solo si hay al menos una actividad seleccionada

2. **Guard — sin permiso**
   - DADO un usuario sin `calificaciones:importar`
   - CUANDO navega a `/comision/:id/importar`
   - ENTONCES es redirigido a `/forbidden`

3. **Error de upload**
   - DADO un error del servidor (4xx/5xx)
   - CUANDO el usuario sube el archivo
   - ENTONCES se muestra un mensaje de error descriptivo
   - Y el formulario queda en estado idle para reintentar

### SC-02 — TablaAtrasados

**Actor**: PROFESOR/TUTOR con permiso `analisis:ver`

**Escenarios:**

1. **Happy path — lista cargada**
   - DADO datos de alumnos atrasados desde GET `/api/v1/analisis/atrasados`
   - CUANDO la página carga
   - ENTONCES se muestra una tabla con columnas: nombre, email, entregas faltantes, promedio
   - Y se puede filtrar por cohorte_id via query param

2. **Estado vacío**
   - DADO respuesta con lista vacía
   - CUANDO la página carga
   - ENTONCES se muestra mensaje "No hay alumnos atrasados"

3. **Guard — sin permiso**
   - DADO usuario sin `analisis:ver`
   - CUANDO navega a la ruta
   - ENTONCES redirige a `/forbidden`

### SC-03 — ComunicarAtrasados

**Actor**: PROFESOR con permiso `comunicaciones:enviar`

**Escenarios:**

1. **Happy path — envío exitoso**
   - DADO alumnos seleccionados de la tabla
   - CUANDO el usuario confirma el envío
   - ENTONCES se llama POST `/api/v1/comunicaciones`
   - Y se muestra el estado de cada mensaje (Pendiente inicialmente)

2. **Preview antes de enviar**
   - DADO al menos un alumno seleccionado
   - CUANDO el usuario hace click en "Vista previa"
   - ENTONCES se muestra el cuerpo del mensaje renderizado

3. **Guard — sin permiso**
   - DADO usuario sin `comunicaciones:enviar`
   - CUANDO navega a la ruta
   - ENTONCES redirige a `/forbidden`

### SC-04 — MonitorSeguimiento

**Actor**: PROFESOR/TUTOR con permiso `analisis:ver`

**Escenarios:**

1. **Happy path — métricas cargadas**
   - DADO datos de GET `/api/v1/metricas/docente`
   - CUANDO la página carga
   - ENTONCES muestra: total importaciones, total comunicaciones enviadas, última importación
   - Y lista las últimas calificaciones cargadas

2. **Guard — sin permiso**
   - DADO usuario sin `analisis:ver`
   - CUANDO navega a la ruta
   - ENTONCES redirige a `/forbidden`

### SC-05 — ConfigUmbral

**Actor**: PROFESOR con permiso `calificaciones:importar`

**Escenarios:**

1. **Happy path — guardar umbral**
   - DADO el formulario con porcentaje válido (0–100)
   - CUANDO el usuario guarda
   - ENTONCES se llama PATCH `/api/v1/umbral/:materiaId`
   - Y se muestra confirmación de éxito

2. **Validación — porcentaje inválido**
   - DADO un valor fuera del rango 0–100
   - CUANDO el usuario intenta guardar
   - ENTONCES Zod reporta error y el submit no se ejecuta

3. **Carga inicial del umbral vigente**
   - CUANDO la página carga
   - ENTONCES GET `/api/v1/umbral/:materiaId` pre-rellena el formulario con el valor actual

4. **Guard — sin permiso**
   - DADO usuario sin `calificaciones:importar`
   - CUANDO navega a la ruta
   - ENTONCES redirige a `/forbidden`
