## ADDED Requirements

### Requirement: Rotación de refresh token

El sistema SHALL exponer `POST /api/auth/refresh` que recibe un refresh token, verifica su firma y expiración, valida que su `jti` exista y esté activo (`revoked_at` null), lo revoca y emite un par nuevo de access + refresh. El nuevo refresh SHALL llevar `parent_jti` igual al `jti` rotado y el mismo `family_root_jti`. La identidad y el tenant SHALL derivarse del token verificado, nunca del cuerpo de la petición.

#### Scenario: Rotación exitosa

- **WHEN** se presenta un refresh activo y vigente
- **THEN** el sistema revoca ese `jti`, emite un par nuevo cuyo refresh tiene `parent_jti` = el anterior y el mismo `family_root_jti`, y responde 200

#### Scenario: Refresh expirado

- **WHEN** se presenta un refresh cuyo `exp` ya pasó
- **THEN** el sistema responde 401 y no emite nuevos tokens

### Requirement: Detección de replay y family invalidation

El sistema SHALL detectar el reuso de un refresh ya rotado (un `jti` inexistente o ya revocado presentado de nuevo) como una señal de robo de token y SHALL revocar TODA la familia (`family_root_jti`), invalidando todas las sesiones derivadas de ese login.

#### Scenario: Reuso de un refresh ya rotado

- **WHEN** se presenta un refresh cuyo `jti` ya fue revocado por una rotación previa
- **THEN** el sistema revoca todos los refresh con el mismo `family_root_jti` que aún estén activos y responde 401

#### Scenario: Family invalidation deja la familia muerta

- **WHEN** se dispara la family invalidation de una familia
- **THEN** ningún refresh de esa familia puede volver a rotarse exitosamente
