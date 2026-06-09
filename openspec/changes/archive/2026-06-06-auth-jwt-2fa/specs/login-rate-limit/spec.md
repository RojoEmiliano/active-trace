## ADDED Requirements

### Requirement: Rate limiting de intentos fallidos de login

El sistema SHALL limitar a 5 intentos fallidos (respuestas 401) por par (IP, email) dentro de una ventana de 60 segundos en `POST /api/auth/login`. Al superar el umbral, el sistema SHALL responder 429 antes de validar credenciales. Solo los intentos fallidos SHALL contar; los logins exitosos NO SHALL consumir cuota. El estado del limiter SHALL ser reseteable (para tests deterministas).

#### Scenario: Quinto intento fallido bloquea

- **WHEN** un mismo par (IP, email) acumula 5 intentos fallidos dentro de 60 segundos
- **THEN** el siguiente intento responde 429 sin validar credenciales

#### Scenario: Login exitoso no consume cuota

- **WHEN** se realizan logins exitosos para un par (IP, email)
- **THEN** ninguno de ellos cuenta hacia el límite de intentos fallidos

#### Scenario: La ventana expira

- **WHEN** los intentos fallidos previos tienen más de 60 segundos de antigüedad
- **THEN** se descartan y el par (IP, email) vuelve a poder intentar

#### Scenario: Reset entre tests

- **WHEN** se resetea el limiter
- **THEN** el conteo de intentos para todos los pares (IP, email) queda en cero
