## ADDED Requirements

### Requirement: Importar calificaciones desde archivo LMS
El sistema SHALL procesar archivos xlsx/csv exportados desde el LMS y extraer calificaciones por alumno y actividad. El parser MUST detectar automáticamente columnas de actividades (numéricas y textuales) vs. columnas de metadatos (nombre, email, etc.). Filas sin email o con email no encontrado en el padrón MUST registrarse con `entrada_padron_id = NULL`. El límite es 5000 filas por archivo.

#### Scenario: Vista previa antes de confirmar
- **WHEN** `POST /api/v1/calificaciones/importar?confirmar=false` con archivo válido
- **THEN** el sistema retorna las actividades detectadas y una muestra de las primeras 10 filas, sin persistir nada

#### Scenario: Importación confirmada crea Calificacion por alumno/actividad
- **WHEN** `POST /api/v1/calificaciones/importar?confirmar=true` con archivo válido y lista de actividades seleccionadas
- **THEN** el sistema crea N registros `Calificacion` (uno por alumno×actividad seleccionada), emite audit `CALIFICACIONES_IMPORTAR` y retorna 201

#### Scenario: Alumno sin email en el padrón no bloquea la importación
- **WHEN** una fila del archivo no tiene email coincidente en `EntradaPadron`
- **THEN** `Calificacion.entrada_padron_id` queda NULL y la calificación se persiste igualmente

#### Scenario: Archivo con extensión no soportada retorna 422
- **WHEN** `POST /api/v1/calificaciones/importar` con archivo `.txt`
- **THEN** el sistema retorna 422 con mensaje descriptivo

### Requirement: Campo `aprobado` derivado según tipo de nota
El sistema SHALL calcular el campo `aprobado` en `Calificacion` al momento de la importación. Para notas numéricas: `nota_numerica >= umbral_pct / 100 * nota_maxima` (o directamente >= umbral si la nota ya es porcentual). Para notas textuales: `nota_textual IN valores_aprobatorios` del `UmbralMateria` de la asignación. Si no existe `UmbralMateria` para la asignación, se usa umbral_pct = 60 con valores_aprobatorios por defecto = ["Satisfactorio", "Supera lo esperado"].

#### Scenario: Nota numérica >= umbral → aprobado=True
- **WHEN** se importa una calificación con `nota_numerica=75` y el umbral de la materia es 60
- **THEN** `Calificacion.aprobado = True`

#### Scenario: Nota numérica < umbral → aprobado=False
- **WHEN** se importa una calificación con `nota_numerica=45` y el umbral de la materia es 60
- **THEN** `Calificacion.aprobado = False`

#### Scenario: Nota textual en conjunto aprobatorio → aprobado=True
- **WHEN** se importa una calificación con `nota_textual="Satisfactorio"` y ese valor está en `valores_aprobatorios`
- **THEN** `Calificacion.aprobado = True`

#### Scenario: Nota textual fuera del conjunto → aprobado=False
- **WHEN** se importa una calificación con `nota_textual="No entregado"` y ese valor NO está en `valores_aprobatorios`
- **THEN** `Calificacion.aprobado = False`

### Requirement: Importar reporte de finalización (TPs sin nota)
El sistema SHALL procesar el reporte de finalización del LMS (xlsx/csv) y retornar la lista de alumnos con actividades marcadas como entregadas pero sin calificación registrada. Esta operación NO persiste calificaciones — solo retorna el análisis.

#### Scenario: Reporte de finalización retorna alumnos con TPs sin nota
- **WHEN** `POST /api/v1/calificaciones/importar-finalizacion` con archivo válido de finalización
- **THEN** el sistema retorna lista de `{alumno, actividad}` donde la actividad está finalizada pero sin nota en `Calificacion`

#### Scenario: Sin TPs pendientes retorna lista vacía
- **WHEN** todos los alumnos con actividad finalizada ya tienen `Calificacion` registrada
- **THEN** el sistema retorna `[]`

### Requirement: Aislamiento multi-tenant en calificaciones
El sistema SHALL garantizar que un tenant no pueda acceder ni modificar calificaciones de otro tenant. Todos los queries MUST filtrar por `tenant_id` proveniente de la sesión JWT.

#### Scenario: Tenant B no accede a calificaciones de Tenant A
- **WHEN** usuario de Tenant B consulta calificaciones de una materia de Tenant A
- **THEN** el sistema retorna lista vacía o 404, nunca datos de Tenant A
