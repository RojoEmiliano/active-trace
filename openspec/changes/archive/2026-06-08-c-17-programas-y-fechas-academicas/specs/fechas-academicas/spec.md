## ADDED Requirements

### Requirement: Crear fecha académica
El sistema SHALL permitir a un usuario con permiso `estructura:gestionar` registrar una fecha evaluativa (Parcial, TP, Coloquio, Recuperatorio) para una combinación materia × cohorte × tipo × número dentro del tenant activo. La combinación `(tenant_id, materia_id, cohorte_id, tipo, numero)` SHALL ser única entre registros activos.

#### Scenario: Creación exitosa
- **WHEN** un usuario con permiso `estructura:gestionar` envía `POST /api/fechas-academicas` con `materia_id`, `cohorte_id`, `tipo`, `numero`, `periodo`, `fecha` y `titulo` válidos
- **THEN** el sistema SHALL crear el registro `FechaAcademica` con `tenant_id` del JWT y retornar `201 Created` con el recurso creado

#### Scenario: Rechazo por duplicado activo
- **WHEN** ya existe una `FechaAcademica` activa con la misma combinación `(tenant_id, materia_id, cohorte_id, tipo, numero)`
- **THEN** el sistema SHALL retornar `409 Conflict` indicando la colisión

#### Scenario: Rechazo sin permiso
- **WHEN** un usuario sin permiso `estructura:gestionar` intenta crear una fecha académica
- **THEN** el sistema SHALL retornar `403 Forbidden`

#### Scenario: Aislamiento de tenant
- **WHEN** un usuario del tenant A crea o consulta fechas académicas
- **THEN** el sistema SHALL operar únicamente sobre registros con `tenant_id` del tenant A

---

### Requirement: Editar fecha académica
El sistema SHALL permitir modificar los campos editables (`fecha`, `titulo`, `periodo`) de una `FechaAcademica` existente dentro del tenant.

#### Scenario: Edición exitosa
- **WHEN** un usuario con permiso `estructura:gestionar` envía `PATCH /api/fechas-academicas/{id}` con campos válidos
- **THEN** el sistema SHALL actualizar únicamente los campos provistos y retornar `200 OK` con el recurso actualizado

#### Scenario: Edición de registro inexistente
- **WHEN** el `id` no corresponde a una fecha académica activa del tenant
- **THEN** el sistema SHALL retornar `404 Not Found`

---

### Requirement: Eliminar fecha académica
El sistema SHALL permitir eliminar lógicamente (soft delete) una fecha académica.

#### Scenario: Soft delete exitoso
- **WHEN** un usuario con permiso `estructura:gestionar` envía `DELETE /api/fechas-academicas/{id}`
- **THEN** el sistema SHALL marcar el registro como eliminado y retornar `204 No Content`

#### Scenario: Eliminación de registro ya borrado
- **WHEN** el `id` corresponde a un registro ya eliminado lógicamente
- **THEN** el sistema SHALL retornar `404 Not Found`

---

### Requirement: Listar fechas académicas
El sistema SHALL proveer un listado tabular de fechas académicas filtrable por materia, cohorte, tipo y período.

#### Scenario: Listado con filtros
- **WHEN** un usuario autenticado envía `GET /api/fechas-academicas` con parámetros opcionales `materia_id`, `cohorte_id`, `tipo` y/o `periodo`
- **THEN** el sistema SHALL retornar la lista de fechas académicas activas del tenant que coincidan con los filtros provistos, ordenadas por `fecha` ascendente

#### Scenario: Listado vacío
- **WHEN** no existen fechas académicas activas para los filtros provistos dentro del tenant
- **THEN** el sistema SHALL retornar `200 OK` con lista vacía

---

### Requirement: Generar fragmento LMS
El sistema SHALL generar un fragmento de texto estructurado (markdown) con las fechas evaluativas de una materia × cohorte, listo para publicar en el aula virtual del LMS.

#### Scenario: Generación de fragmento con fechas existentes
- **WHEN** un usuario autenticado envía `GET /api/fechas-academicas/fragmento-lms?materia_id=&cohorte_id=`
- **THEN** el sistema SHALL retornar `200 OK` con un campo `fragmento` que contiene el texto markdown con todas las fechas activas de esa combinación, agrupadas por tipo y ordenadas por fecha ascendente

#### Scenario: Fragmento sin fechas disponibles
- **WHEN** no existen fechas académicas activas para la combinación materia × cohorte dentro del tenant
- **THEN** el sistema SHALL retornar `200 OK` con `fragmento` vacío (cadena vacía o mensaje indicativo), sin error
