## ADDED Requirements

### Requirement: AuditoriaPage maneja error state de API
La página `AuditoriaPage` SHALL manejar el estado de error devuelto por el hook `useAuditoriaLog`. Cuando `isError` es `true`, SHALL renderizar un estado de error visible con un mensaje descriptivo y un botón "Reintentar" que invoque `refetch()`. No SHALL renderizar "sin datos" ni una tabla vacía ante un error de API.

#### Scenario: Error 500 muestra error state con retry
- **WHEN** la API `/api/v1/auditoria/log` responde con HTTP 500
- **THEN** `AuditoriaPage` muestra un mensaje de error (no una tabla vacía) y un botón "Reintentar"

#### Scenario: Error 403 muestra error state con retry
- **WHEN** la API `/api/v1/auditoria/log` responde con HTTP 403
- **THEN** `AuditoriaPage` muestra un mensaje de error y un botón "Reintentar"

#### Scenario: Click en Reintentar invoca refetch
- **WHEN** el usuario hace click en "Reintentar" en el error state
- **THEN** se invoca `refetch()` del hook `useAuditoriaLog`

### Requirement: Mock MSW de auditoría intercepta URL correcta
El handler MSW de auditoría en `handlers.ts` SHALL interceptar la URL `/api/v1/auditoria/log` (con sufijo `/log`). No SHALL interceptar `/api/v1/auditoria` sin sufijo, ya que esa URL no existe en el servicio real.

#### Scenario: Handler intercepta /api/v1/auditoria/log
- **WHEN** el servicio `auditoriaService` realiza `GET /api/v1/auditoria/log`
- **THEN** el handler MSW intercepta la request y devuelve los datos mock

#### Scenario: Tests de AuditoriaPage con datos mock reales
- **WHEN** se ejecutan los tests de `AuditoriaPage` en entorno MSW
- **THEN** los tests reciben datos del handler y verifican que los registros se renderizan en la tabla

### Requirement: Detalle de log sin doble stringify
La representación del campo `detalle` en la tabla de `AuditoriaPage` SHALL calcular el JSON stringificado una única vez por fila. No SHALL invocarse `JSON.stringify(log.detalle)` más de una vez para renderizar el preview y el indicador de truncamiento de una misma fila.

#### Scenario: Un único stringify por fila de log
- **WHEN** se renderiza la tabla de `AuditoriaPage` con N registros
- **THEN** para cada fila, `JSON.stringify(log.detalle)` se invoca exactamente una vez, asignado a una variable local antes de usarse en el JSX
