## Why

El sistema carece de un canal institucional para publicar novedades y alertas dirigidas a segmentos específicos de usuarios (por materia, cohorte o rol). Sin este módulo no es posible comunicar cambios de fechas, alertas académicas o avisos de inicio de período de forma controlada y con trazabilidad de lectura. FL-09 (publicación de aviso) y la funcionalidad F3.5 ya están especificadas en la KB pero no tienen implementación.

## What Changes

- Nuevo modelo `Aviso` con alcance configurable (Global / PorMateria / PorCohorte / PorRol), severidad (Info / Advertencia / Crítico), ventana de vigencia (`inicio_en` / `fin_en`), orden de prioridad, estado activo y flag `requiere_ack`.
- Nuevo modelo `AcknowledgmentAviso` que registra confirmaciones de lectura por usuario; los contadores se derivan de esta tabla (no denormalizados).
- ABM de avisos restringido al permiso `avisos:publicar` (COORDINADOR / ADMIN).
- Endpoint de visualización para el usuario autenticado: devuelve solo los avisos vigentes y aplicables a su rol/alcance/cohorte (RN-18, RN-19, RN-20).
- Endpoint de confirmación de lectura (ACK): cualquier usuario autenticado puede confirmar un aviso que `requiere_ack = true`; el aviso deja de aparecer en su feed una vez confirmado.
- Migración Alembic `0NN_aviso_acknowledgment_aviso` con tablas `aviso` y `acknowledgment_aviso`.
- Auditoría: `AVISO_PUBLICAR`, `AVISO_ACK`.

## Capabilities

### New Capabilities

- `avisos-y-acknowledgment`: ABM de avisos institucionales con alcance multi-dimensión, ventana de vigencia, severidad y confirmación de lectura. Incluye lógica de filtrado por destinatario (rol/cohorte/materia), contadores derivados de `AcknowledgmentAviso` y endpoints REST bajo `/api/avisos/`.

### Modified Capabilities

<!-- Ninguna especificación existente cambia de requerimiento funcional. -->

## Impact

- **Nuevas tablas**: `aviso`, `acknowledgment_aviso` (migración Alembic).
- **Nuevos endpoints**: `GET /api/avisos/` (feed del usuario), `POST /api/avisos/` (crear), `PUT /api/avisos/{id}` (editar), `DELETE /api/avisos/{id}` (soft delete), `POST /api/avisos/{id}/ack` (confirmar lectura), `GET /api/avisos/{id}/acks` (contadores — solo COORDINADOR/ADMIN).
- **Permiso nuevo**: `avisos:publicar` (gestión), implícito `avisos:ver` para todos los roles autenticados.
- **Sin dependencias externas nuevas**: se integra con la capa de auth/sesión y el módulo de auditoría (C-05) ya existente.
- **Afecta**: capa de modelos SQLAlchemy, repositorios, servicios, routers y suite de tests.
