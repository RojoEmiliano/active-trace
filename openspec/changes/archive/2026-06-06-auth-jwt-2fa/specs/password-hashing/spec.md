## ADDED Requirements

### Requirement: Hashing de passwords con Argon2id

El sistema SHALL hashear todas las contraseñas con Argon2id mediante `hash_password(plain) -> str` y verificarlas mediante `verify_password(plain, hashed) -> bool`. Las contraseñas NUNCA SHALL almacenarse en texto plano ni con hashing débil (MD5/SHA simple). El hash NUNCA SHALL loggearse.

#### Scenario: Hash y verificación correcta

- **WHEN** se hashea una contraseña y luego se verifica con la misma contraseña
- **THEN** `verify_password` devuelve `True`

#### Scenario: Verificación con contraseña incorrecta

- **WHEN** se verifica un hash contra una contraseña distinta
- **THEN** `verify_password` devuelve `False`

#### Scenario: Hashes no deterministas

- **WHEN** se hashea la misma contraseña dos veces
- **THEN** los dos hashes resultantes difieren (salt aleatorio) y ambos verifican correctamente

#### Scenario: El hash no es la contraseña

- **WHEN** se inspecciona el resultado de `hash_password`
- **THEN** el string resultante no contiene la contraseña en claro y tiene el formato Argon2id (`$argon2id$...`)
