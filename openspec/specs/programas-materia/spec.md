## ADDED Requirements

### Requirement: Asociar programa de materia
El sistema SHALL permitir a un usuario con permiso `estructura:gestionar` subir y asociar un programa oficial (documento) a una combinación materia × carrera × cohorte dentro del tenant activo. La referencia al archivo es un texto opaco provisto por el cliente; el sistema no valida ni accede al contenido del archivo.

#### Scenario: Asociación exitosa de programa nuevo
- **WHEN** un usuario con permiso `estructura:gestionar` envía `POST /api/programas` con `materia_id`, `carrera_id`, `cohorte_id`, `titulo` y `referencia_archivo` válidos
- **THEN** el sistema SHALL crear un registro `ProgramaMateria` con los datos provistos, `tenant_id` derivado del JWT del usuario, y retornar `201 Created` con el recurso creado

#### Scenario: Reemplazo de programa existente
- **WHEN** ya existe un `ProgramaMateria` activo para la misma combinación `(tenant_id, materia_id, carrera_id, cohorte_id)` y el usuario envía uno nuevo
- **THEN** el sistema SHALL hacer soft delete del programa anterior y crear el nuevo registro, retornando `201 Created`

#### Scenario: Rechazo sin permiso
- **WHEN** un usuario sin permiso `estructura:gestionar` intenta crear o modificar un programa
- **THEN** el sistema SHALL retornar `403 Forbidden`

#### Scenario: Aislamiento de tenant
- **WHEN** un usuario del tenant A consulta programas
- **THEN** el sistema SHALL retornar únicamente registros con `tenant_id` igual al del tenant A, sin exponer datos de otros tenants

---

### Requirement: Consultar programa de materia
El sistema SHALL permitir recuperar el programa vigente para una combinación materia × carrera × cohorte dentro del tenant.

#### Scenario: Consulta de programa existente
- **WHEN** un usuario autenticado envía `GET /api/programas?materia_id=&carrera_id=&cohorte_id=`
- **THEN** el sistema SHALL retornar el registro `ProgramaMateria` activo (no eliminado) para esa combinación dentro del tenant del usuario

#### Scenario: Programa inexistente
- **WHEN** no existe un programa activo para la combinación solicitada
- **THEN** el sistema SHALL retornar `404 Not Found`

---

### Requirement: Eliminar programa de materia
El sistema SHALL permitir hacer soft delete de un programa de materia existente.

#### Scenario: Soft delete exitoso
- **WHEN** un usuario con permiso `estructura:gestionar` envía `DELETE /api/programas/{id}`
- **THEN** el sistema SHALL marcar el registro como eliminado (soft delete) y retornar `204 No Content`, sin borrar físicamente el registro de la base de datos

#### Scenario: Programa ya eliminado
- **WHEN** el `id` referenciado corresponde a un registro ya eliminado lógicamente
- **THEN** el sistema SHALL retornar `404 Not Found`
