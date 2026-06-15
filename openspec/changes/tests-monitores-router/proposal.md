# Proposal: tests-monitores-router

**Change**: `tests-monitores-router`
**Type**: test
**Governance**: BAJO
**Delivery**: single PR
**Status**: proposed

---

## 1. Intent

El módulo de monitores (`/api/v1/monitores/general` y `/api/v1/monitores/seguimiento`) no tiene archivo de tests de integración de router. El código de producción ya existe en `backend/app/api/v1/routers/monitores.py` y `backend/app/services/monitor_service.py` (implementados en C-11), pero el archivo `backend/tests/test_monitores_router.py` no existe. Hay tests de servicio y de router para otros módulos (por ejemplo `test_analisis_router.py` cubre los endpoints `/api/v1/analisis/*`), pero los endpoints de monitores no están cubiertos a nivel de integración HTTP.

Las reglas de negocio afectadas son críticas para la correcta segmentación por rol y tenant:
- **RN-06**: umbral de atraso configurable por materia — el monitor refleja qué alumnos superaron el umbral.
- **RN-09**: clasificación de estado por alumno — el monitor agrupa el estado de cada alumno.
- **Scope de coordinador**: un COORDINADOR solo ve alumnos de su cohorte; un usuario de tenant B no puede ver datos de tenant A.

Este change crea `backend/tests/test_monitores_router.py` siguiendo exactamente el patrón de `test_analisis_router.py`: fixtures de DB efímera, helpers `_make_user_con_permiso` / `_make_user_sin_permiso`, cliente HTTP async con `ASGITransport`. No modifica ningún archivo de producción.

**Success looks like**:
- `pytest backend/tests/test_monitores_router.py -v` pasa completamente en CI.
- Los tests cubren: 403 sin permiso, 200 con permiso correcto, scope de tenant (tenant A no ve tenant B), y el filtro de rol en `/general` (solo COORDINADOR/ADMIN pueden acceder).
- La suite completa sigue verde (`pytest backend/ -q`).
- La cobertura de líneas de `backend/app/api/v1/routers/monitores.py` y `backend/app/services/monitor_service.py` sube.

---

## 2. Scope

### Commit único: `test(monitores): tests de integración de router`
- `backend/tests/test_monitores_router.py` — NUEVO archivo con:
  - Fixtures de DB efímera (mismas que `test_analisis_router.py`): `all_tables`, `db_session`, `tenant`
  - Helpers de usuario: `_make_user_con_permiso(permiso="atrasados:ver")` y `_make_user_sin_permiso`
  - Helper de autenticación: `_get_token(client, email, password)`
  - Tests de `GET /api/v1/monitores/general`
  - Tests de `GET /api/v1/monitores/seguimiento`

---

## 3. Out of Scope

- No modificar `backend/app/api/v1/routers/monitores.py` ni `backend/app/services/monitor_service.py`.
- No agregar tests de carga de performance.
- No agregar tests de la UI frontend para el módulo de monitor.
- No cubrir el endpoint `GET /api/v1/analisis/*` — ya cubierto por `test_analisis_router.py`.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| El fixture `_make_user_con_permiso` con `permiso="atrasados:ver"` puede fallar si el permiso no está en el catálogo | Copiar el helper de `test_analisis_router.py` exactamente — ese helper crea el permiso si no existe (`if p is None: db_session.add(Permiso(...))`) |
| El endpoint `/general` requiere verificación de rol (COORDINADOR/ADMIN) en el Service, no en el guard | Crear también un usuario con `atrasados:ver` pero sin rol COORDINADOR — el test espera que el endpoint devuelva 403 o una lista vacía según la lógica del Service |
| Los datos de monitor requieren `Calificacion` y `UmbralMateria` para mostrar resultados | Para el test 200 basta con que el endpoint responda sin error aunque la lista esté vacía — no hace falta poblar calificaciones |
