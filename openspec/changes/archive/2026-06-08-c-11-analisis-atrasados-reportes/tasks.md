## 1. RBAC — Permiso atrasados:ver

- [x] 1.1 Agregar `atrasados:ver` al seed de permisos (migración de datos o fixture de test); asignar a roles TUTOR, PROFESOR, COORDINADOR, ADMIN
- [x] 1.2 Verificar en tests existentes que el permiso nuevo no rompe la resolución de permisos efectivos

## 2. Schemas Pydantic (response DTOs)

- [x] 2.1 Crear `backend/app/schemas/analisis.py` con schemas: `AlumnoAtrasadoSchema`, `RankingItemSchema`, `ReporteRapidoSchema`, `NotaFinalSchema`, `TpSinCorregirSchema`; todos con `extra='forbid'`
- [x] 2.2 Crear `backend/app/schemas/monitores.py` con schemas: `MonitorEntradaSchema`, `MonitorFiltrosSchema`

## 3. Repositories (acceso a datos)

- [x] 3.1 Crear `backend/app/repositories/analisis_repo.py` con `AnalisisRepository`: métodos `get_calificaciones_by_materia_cohorte`, `get_entradas_padron_by_materia_cohorte`, `get_umbral_by_asignacion`; todos filtran por `tenant_id`
- [x] 3.2 Agregar método `get_alumnos_by_asignacion_tutor` y `get_alumnos_by_materia_cohorte` para los monitores

## 4. Services — Módulo analisis-atrasados

- [x] 4.1 Crear `backend/app/services/analisis_service.py`
- [x] 4.2 Implementar `calcular_atrasados(materia_id, cohorte_id, tenant_id, user_id)` → aplica RN-06 en memoria sobre datos del repo
- [x] 4.3 Implementar `calcular_ranking(materia_id, cohorte_id, tenant_id)` → aplica RN-09 (excluir sin ninguna aprobada), ordena desc
- [x] 4.4 Implementar `calcular_reporte_rapido(materia_id, cohorte_id, tenant_id)` → métricas consolidadas
- [x] 4.5 Implementar `calcular_notas_finales(materia_id, cohorte_id, tenant_id)` → agrupa actividades y promedia
- [x] 4.6 Implementar `calcular_tps_sin_corregir(materia_id, cohorte_id, tenant_id)` → cruza finalización LMS con calificaciones; filtra solo escala textual (RN-07, RN-08)

## 5. Services — Módulo monitores

- [x] 5.1 Crear `backend/app/services/monitor_service.py`
- [x] 5.2 Implementar `get_monitor_general(tenant_id, filtros)` → todos los alumnos del tenant (solo COORDINADOR/ADMIN)
- [x] 5.3 Implementar `get_monitor_seguimiento(tenant_id, user_id, rol, filtros)` → alumnos asignados al usuario; aplica filtro de fechas solo para COORDINADOR/ADMIN

## 6. Routers

- [x] 6.1 Crear `backend/app/api/v1/routers/analisis.py` con prefix `/api/v1/analisis` y tag `analisis`
- [x] 6.2 `GET /atrasados` — guard `atrasados:ver`; delega a `AnalisisService.calcular_atrasados`
- [x] 6.3 `GET /ranking` — guard `atrasados:ver`; delega a `AnalisisService.calcular_ranking`
- [x] 6.4 `GET /reporte` — guard `atrasados:ver`; delega a `AnalisisService.calcular_reporte_rapido`
- [x] 6.5 `GET /notas-finales` — guard `atrasados:ver`; soporta `?formato=csv` → `StreamingResponse`
- [x] 6.6 `GET /tps-sin-corregir` — guard `atrasados:ver`; soporta `?formato=csv` → `StreamingResponse`
- [x] 6.7 Crear `backend/app/api/v1/routers/monitores.py` con prefix `/api/v1/monitores`
- [x] 6.8 `GET /general` — guard `atrasados:ver` + verificación de rol COORDINADOR/ADMIN en Service
- [x] 6.9 `GET /seguimiento` — guard `atrasados:ver`; filtros opcionales incluyendo fechas
- [x] 6.10 Registrar ambos routers en `backend/app/main.py`

## 7. Tests (Strict TDD)

- [x] 7.1 Safety net: ejecutar suite existente, verificar baseline verde
- [x] 7.2 Tests de `AnalisisService.calcular_atrasados`: alumno con faltante, alumno con nota insuficiente, alumno aprobado no aparece, aislamiento tenant
- [x] 7.3 Tests de `AnalisisService.calcular_ranking`: excluye sin aprobadas (RN-09), orden descendente
- [x] 7.4 Tests de `AnalisisService.calcular_tps_sin_corregir`: textual sin nota aparece, numérico sin nota NO aparece (RN-08)
- [x] 7.5 Tests de `AnalisisService.calcular_notas_finales`: agrupación y promedio correcto
- [x] 7.6 Tests de `MonitorService.get_monitor_seguimiento`: tutor ve solo sus alumnos, filtro de fechas solo para COORDINADOR
- [x] 7.7 Tests de integración (routers): `GET /api/v1/analisis/atrasados` sin permiso → 403; con permiso → 200
- [x] 7.8 Tests de exportación CSV: response con `Content-Type: text/csv` y `Content-Disposition: attachment`
- [x] 7.9 Ejecutar suite completa: `pytest --cov --cov-report=term-missing`; verificar ≥80% líneas y ≥90% reglas de negocio
