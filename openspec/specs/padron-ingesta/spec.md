## ADDED Requirements

### Requirement: Versionado del padrón por materia y cohorte
El sistema SHALL gestionar el padrón de alumnos de forma versionada: cada `VersionPadron` representa una carga del padrón para una tripleta `(tenant_id, materia_id, cohorte_id)`. Solo UNA versión puede estar `activa=True` por tripleta en simultáneo. Activar una nueva versión MUST desactivar la anterior en la misma transacción atómica, sin borrarla.

#### Scenario: Activar una nueva versión desactiva la anterior
- **WHEN** se carga un segundo padrón para la misma tripleta `(materia_id, cohorte_id)`
- **THEN** la versión anterior queda con `activa=False` y la nueva queda con `activa=True`, ambas persistidas en la DB

#### Scenario: Historial de versiones preservado
- **WHEN** un ADMIN consulta `GET /api/v1/padron/versiones?materia_id=X&cohorte_id=Y`
- **THEN** el sistema retorna todas las versiones de esa tripleta (activas e inactivas) ordenadas por `cargado_at` descendente

#### Scenario: Tenant isolation en versionado
- **WHEN** el tenant A tiene una versión activa para la misma tripleta que el tenant B
- **THEN** cada tenant ve exclusivamente su propia versión activa; los cambios de uno no afectan al otro

---

### Requirement: Import de padrón desde archivo xlsx/csv
El sistema SHALL proveer `POST /api/v1/padron/cargar` que acepte un archivo `.xlsx` o `.csv` con columnas `nombre`, `apellidos`, `email` (requeridas) y `comision` (opcional). El endpoint opera en dos modos controlados por el query param `confirmar` (default `false`).

#### Scenario: Preview sin persistir (confirmar=false)
- **WHEN** un PROFESOR hace `POST /api/v1/padron/cargar?confirmar=false` con archivo válido
- **THEN** el sistema retorna HTTP 200 con `{"filas": N, "warnings": [...], "preview": [primeras 10 filas]}` sin crear ningún objeto en la DB

#### Scenario: Carga confirmada crea VersionPadron y EntradaPadron
- **WHEN** un PROFESOR hace `POST /api/v1/padron/cargar?confirmar=true` con materia_id, cohorte_id y archivo válido
- **THEN** el sistema retorna HTTP 201 con la nueva `VersionPadron` creada (activa), genera N `EntradaPadron`, registra audit `PADRON_CARGAR`

#### Scenario: Filas con email vacío son ignoradas con warning
- **WHEN** el archivo contiene una fila sin valor en la columna email
- **THEN** esa fila se omite sin lanzar error; el campo `warnings` del response incluye el número de fila omitida

#### Scenario: Archivo con más de 5000 filas es rechazado
- **WHEN** el archivo tiene más de 5000 filas de datos
- **THEN** el sistema retorna HTTP 422 sin procesar ninguna fila

#### Scenario: Formato no soportado es rechazado
- **WHEN** el usuario sube un archivo con extensión distinta a `.xlsx` o `.csv`
- **THEN** el sistema retorna HTTP 422

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `padron:cargar` intenta cargar un padrón
- **THEN** el sistema retorna HTTP 403

---

### Requirement: Vaciado de datos de materia (F1.5)
El sistema SHALL proveer `POST /api/v1/padron/vaciar` que soft-delete todas las `EntradaPadron` y marque como inactivas todas las `VersionPadron` para la tripleta indicada, sin afectar datos de otras materias o cohortes del mismo tenant. Requiere permiso `padron:cargar`. Genera audit `PADRON_VACIAR`.

#### Scenario: Vaciar elimina soft-delete las entradas de la materia
- **WHEN** un PROFESOR hace `POST /api/v1/padron/vaciar` con su materia_id y cohorte_id
- **THEN** todas las EntradaPadron de esa tripleta quedan con `deleted_at` seteado; todas las VersionPadron quedan con `activa=False`

#### Scenario: Vaciado no afecta otras materias del tenant
- **WHEN** el tenant tiene padrón para materia A y materia B, y se vacía la materia A
- **THEN** el padrón de materia B permanece intacto

#### Scenario: Sin permiso retorna 403
- **WHEN** un usuario sin `padron:cargar` intenta vaciar
- **THEN** el sistema retorna HTTP 403

---

### Requirement: Vista previa del padrón activo
El sistema SHALL proveer `GET /api/v1/padron/preview?materia_id=X&cohorte_id=Y` que retorne las `EntradaPadron` de la versión activa actual para la tripleta indicada. Requiere permiso `padron:ver`.

#### Scenario: Preview de versión activa retorna entradas
- **WHEN** un PROFESOR hace `GET /api/v1/padron/preview?materia_id=X&cohorte_id=Y`
- **THEN** el sistema retorna HTTP 200 con la lista de entradas de la versión activa (o lista vacía si no hay versión activa)

#### Scenario: Sin versión activa retorna lista vacía
- **WHEN** no existe versión activa para la tripleta
- **THEN** el sistema retorna HTTP 200 con `[]`
