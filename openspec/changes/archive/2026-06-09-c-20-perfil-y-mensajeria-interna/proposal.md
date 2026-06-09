## Why

Los usuarios autenticados del sistema (TUTOR, PROFESOR, COORDINADOR, ADMIN) carecen de un mecanismo para editar sus propios datos de perfil y de una bandeja de mensajes interna para comunicarse entre sí. Estas capacidades son esenciales para la operación diaria y la coordinación entre roles sin depender de canales externos al sistema.

## What Changes

- **Perfil propio editable** (`GET /api/perfil`, `PATCH /api/perfil`): cualquier usuario autenticado puede ver y editar sus datos editables (nombre, apellidos, banco, CBU/alias, regional, modalidad de cobro). CUIL/CUIT es de solo lectura — nunca modificable por el usuario.
- **Bandeja de mensajes interna** (`GET /api/inbox`, `POST /api/inbox`, `POST /api/inbox/{hilo_id}/mensajes`, `PATCH /api/inbox/{hilo_id}/mensajes/{id}/leer`): hilos de mensajes entre usuarios registrados del mismo tenant. Solo participantes del hilo pueden leer y responder.
- **Sin cambios al cierre de sesión** (F11.3): el logout ya está implementado en C-03, no requiere trabajo nuevo.
- **Nuevas tablas**: `hilos_mensaje`, `mensajes_internos`, `participantes_hilo`.
- **Migración Alembic**: una migración nueva para las tres tablas.

## Capabilities

### New Capabilities
- `perfil-propio`: Visualización y edición del perfil del usuario autenticado. Incluye datos editables (nombre, datos fiscales, CBU, regional, modalidad de cobro) con CUIL como solo lectura.
- `mensajeria-interna`: Bandeja de hilos de mensajes internos entre usuarios del tenant. CRUD de hilos, envío de mensajes en hilo y marcado de lectura individual por mensaje.

### Modified Capabilities
- `usuarios-y-asignaciones`: El endpoint de perfil opera sobre el modelo `Usuario` existente; no cambia requisitos de la spec de usuarios, solo agrega la ruta de perfil propio como sub-capacidad acotada al usuario autenticado.

## Impact

- **Modelos nuevos**: `HiloMensaje`, `MensajeInterno`, `ParticipanteHilo` en `backend/app/models/mensajeria.py`
- **Router nuevo**: `backend/app/routers/perfil.py`, `backend/app/routers/inbox.py`
- **Service nuevo**: `backend/app/services/perfil_service.py`, `backend/app/services/inbox_service.py`
- **Repository nuevo**: `backend/app/repositories/inbox_repository.py`
- **Migración Alembic**: una nueva versión en `backend/alembic/versions/`
- **Tests**: `tests/test_perfil.py`, `tests/test_inbox.py`
- **Sin dependencias bloqueantes**: C-04 (auth) y C-07 (campos de identidad del Usuario) ya están `[x]`; este change los consume directamente.
