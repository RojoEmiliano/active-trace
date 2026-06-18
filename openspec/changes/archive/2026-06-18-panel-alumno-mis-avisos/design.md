# Design — panel-alumno-mis-avisos

## Decisiones de diseño

### D1 — Reutilizar `getAvisos()` del servicio de coordinación
El endpoint `GET /api/v1/avisos/` ya filtra por `tenant_id` y ya excluye avisos acked por el usuario actual (LEFT JOIN en `get_feed`). No se duplica lógica ni endpoint.

### D2 — Sin `acked_by_me` en el schema
No hace falta porque `get_feed` ya excluye del resultado los avisos con `requiere_ack=True` que el usuario confirmó. Tras el ack, el aviso simplemente desaparece del feed. El frontend invalida la query y el aviso no vuelve a aparecer.

### D3 — Seed como migration, no como fixture
El aviso de prueba se inserta via Alembic (migration 026) para que persista en todos los entornos que corran `alembic upgrade head`. `alcance=Global` para que llegue al alumno sin necesitar Asignaciones.

### D4 — `alcance=Global` para que llegue al alumno
Los ALUMNOs no tienen `Asignacion` → `roles_activos=[]` en `get_feed` → avisos `PorRol` no les llegan. Usando `alcance=Global` el aviso es visible para cualquier usuario autenticado del tenant.

### D5 — Permiso gate: `coloquios:reservar` (igual que Mis Notas)
Sin nueva migración. Consistente con el resto de páginas alumno.

## Archivos creados/modificados
- `backend/alembic/versions/20260617_0004_026_seed_aviso_dev.py` — seed aviso global
- `frontend/src/features/alumno/pages/MisAvisosPage.tsx` — nueva
- `frontend/src/features/alumno/hooks/useAlumno.ts` — agregado `useMisAvisos()`
- `frontend/src/app/router.tsx` — ruta `/mis-avisos`
- `frontend/src/app/menuConfig.ts` — ítem "Mis Avisos" 🔔
