## ADDED Requirements

### Requirement: Dependency `get_current_user`

El sistema SHALL proveer una dependency `get_current_user` en `core/dependencies.py` que extrae el JWT del header `Authorization: Bearer`, lo verifica (firma + expiración + tipo access), resuelve la identidad y el `tenant_id` EXCLUSIVAMENTE de los claims del token verificado, y carga el usuario correspondiente. La dependency SHALL ser fail-closed: token ausente, inválido, expirado, de tipo incorrecto, o usuario inexistente/soft-deleted SHALL resultar en 401.

#### Scenario: Token válido resuelve identidad

- **WHEN** una petición presenta un access token válido y vigente
- **THEN** `get_current_user` devuelve el usuario cuyo `id` = `sub` del token, scoped a su `tenant_id` del token

#### Scenario: Sin token

- **WHEN** una petición no presenta header `Authorization`
- **THEN** la dependency responde 401

#### Scenario: Token inválido o expirado

- **WHEN** una petición presenta un token con firma inválida o expirado
- **THEN** la dependency responde 401

### Requirement: Identidad inmutable por parámetros de la petición

El sistema SHALL derivar la identidad y el tenant del usuario únicamente del token verificado. Ningún parámetro de query string, body ni header de negocio SHALL poder alterar quién es el usuario ni su tenant.

#### Scenario: Parámetro de request no suplanta identidad

- **WHEN** una petición presenta un token válido del usuario A pero incluye un `user_id` o `tenant_id` distinto en query/body/header
- **THEN** `get_current_user` ignora esos parámetros y resuelve la identidad y el tenant del usuario A según el token

#### Scenario: tenant_id del token, no del request

- **WHEN** una petición intenta forzar un `tenant_id` por parámetro distinto al del token
- **THEN** el tenant efectivo es el del token verificado, nunca el del parámetro
