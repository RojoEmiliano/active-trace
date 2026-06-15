# Tasks: tests-monitores-router

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~250 (un solo archivo de test nuevo) |
| Suggested split | Single PR (un commit) |

---

## Phase 1: Pre-lectura obligatoria

- [ ] 1.1 Leer `backend/tests/test_analisis_router.py` completo — este es el patrón a seguir exactamente (fixtures, helpers, estructura de tests async)
- [ ] 1.2 Leer `backend/app/api/v1/routers/monitores.py` completo para confirmar los paths exactos, parámetros de query y el guard `require_permission`
- [ ] 1.3 Leer `backend/app/services/monitor_service.py` para entender qué condición verifica para rechazar el acceso de roles no-COORDINADOR en `get_monitor_general()` (si devuelve 403 con `HTTPException` o una lista vacía)
- [ ] 1.4 Leer `backend/tests/conftest.py` para entender qué fixtures globales existen (especialmente `test_engine`) y no duplicarlas
- [ ] 1.5 Capturar baseline de tests: `pytest backend/ -q --tb=no 2>&1 | tail -5` — guardar el número de tests pasando

## Phase 2: RED — escribir tests antes de que pasen

- [ ] 2.1 Crear `backend/tests/test_monitores_router.py` con el boilerplate: imports, `pytestmark = pytest.mark.integration`, copia de `_drop_all_clean`, `all_tables`, `db_session`, `tenant` de `test_analisis_router.py`
- [ ] 2.2 Implementar helper `_make_user_sin_permiso(db_session, tenant)` — copia directa de `test_analisis_router.py`
- [ ] 2.3 Implementar helper `_make_user_con_permiso(db_session, tenant, permiso_nombre)` — copia directa de `test_analisis_router.py`
- [ ] 2.4 Implementar helper `_make_user_coordinador(db_session, tenant)` — usuario con `atrasados:ver` + rol cuyo nombre es `"COORDINADOR"` + `Asignacion` vigente. El nombre del rol debe ser exactamente el que `_get_rol_nombre()` en el router devuelve (leer el helper para confirmarlo)
- [ ] 2.5 Implementar helper `_make_user_tutor_con_permiso(db_session, tenant)` — usuario con `atrasados:ver` + rol `"TUTOR"`
- [ ] 2.6 Implementar helper `_get_token(client, email, password)` — copia de `test_analisis_router.py` si existe, sino crear: POST `/api/v1/auth/login` y retornar `access_token`
- [ ] 2.7 **RED**: escribir (sin implementar) los 7 tests:
  - `test_monitor_general_sin_permiso` → espera 403
  - `test_monitor_general_con_permiso_y_rol_coordinador` → espera 200 + lista
  - `test_monitor_general_con_permiso_pero_rol_tutor_es_403` → espera 403
  - `test_monitor_seguimiento_sin_permiso` → espera 403
  - `test_monitor_seguimiento_con_permiso` → espera 200 + lista
  - `test_monitor_seguimiento_filtro_fecha_desde` → espera 200 con params de fecha
  - `test_monitor_aislamiento_tenant` → usuario tenant A no ve datos de tenant B
- [ ] 2.8 Ejecutar `pytest backend/tests/test_monitores_router.py -v --tb=short` — confirmar que los tests están siendo recogidos (pueden fallar por setup, no por lógica de test aún)

## Phase 3: GREEN — hacer pasar los tests

- [ ] 3.1 Ajustar los helpers de fixture si fallan (especialmente el nombre del rol para COORDINADOR — puede ser "Coordinador", "COORDINADOR" o "coordinador" según cómo `rol_nombre.upper()` lo evalúe en el Service)
- [ ] 3.2 Ajustar la construcción del `AsyncClient` copiando el patrón de `test_analisis_router.py` (`ASGITransport` con la app de FastAPI)
- [ ] 3.3 Implementar el cuerpo del test `test_monitor_aislamiento_tenant` (el más complejo): crear tenant B con un usuario y datos, loguear como usuario de tenant A, verificar que la response no contiene datos de tenant B
- [ ] 3.4 Ejecutar `pytest backend/tests/test_monitores_router.py -v` — todos los tests deben pasar (GREEN)

## Phase 4: TRIANGULATE y REFACTOR

- [ ] 4.1 **TRIANGULATE**: agregar variante de `test_monitor_seguimiento_con_permiso` con parámetros de filtro adicionales (`cohorte_id`, `alumno_nombre`) — verificar que el endpoint acepta los query params sin error 422
- [ ] 4.2 **TRIANGULATE**: agregar variante de `test_monitor_general_con_permiso_y_rol_coordinador` con `materia_id` y `fecha_desde`/`fecha_hasta` como query params — verificar que el filtrado no rompe el endpoint
- [ ] 4.3 **REFACTOR**: si los helpers de fixture son ≥50% del archivo, extraer los duplicados de `test_analisis_router.py` a `backend/tests/helpers.py` o `conftest.py` (solo si el equipo lo aprueba — no romper el patrón existente de cada archivo siendo autosuficiente)

## Verification

- [ ] V1 `pytest backend/tests/test_monitores_router.py -v --tb=short` — todos los tests pasan (verde)
- [ ] V2 `pytest backend/ -q --tb=no` — la suite completa sigue verde (mismo número de tests pasando que el baseline, más los nuevos)
- [ ] V3 `pytest backend/ --cov=app/api/v1/routers/monitores --cov-report=term-missing -q` — la cobertura de `monitores.py` es ≥80%
- [ ] V4 `pytest backend/ --cov=app/services/monitor_service --cov-report=term-missing -q` — la cobertura de `monitor_service.py` contribuye al umbral global
