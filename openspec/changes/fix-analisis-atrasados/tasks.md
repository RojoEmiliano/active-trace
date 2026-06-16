## 1. Safety Net — baseline de tests existentes

- [ ] 1.1 Ejecutar suite de tests existentes de `analisis_service` y registrar la cantidad de tests que pasan (baseline)
- [ ] 1.2 Confirmar que no hay pre-existing failures antes de tocar ningún archivo

## 2. Fix precisión numérica en `_es_aprobado` (TDD)

- [ ] 2.1 RED — Escribir test: `nota_numerica = Decimal("60.0")` con `umbral_pct = 60` → `_es_aprobado` retorna `True` (no atrasado). Confirmar que falla con el código actual si hay riesgo de regresión numérica.
- [ ] 2.2 RED — Escribir test: `nota_numerica = Decimal("59.99")` con `umbral_pct = 60` → `_es_aprobado` retorna `False` (atrasado). Confirmar comportamiento existente.
- [ ] 2.3 GREEN — Modificar `_es_aprobado` en `backend/app/services/analisis_service.py`: cambiar `cal.nota_numerica >= umbral_pct` por `Decimal(str(cal.nota_numerica)) >= Decimal(str(umbral_pct))`. Agregar `from decimal import Decimal` si no está importado.
- [ ] 2.4 GREEN — Ejecutar los dos tests nuevos; confirmar que pasan.
- [ ] 2.5 TRIANGULATE — Agregar test con `nota_numerica = Decimal("59.9999999")` con `umbral_pct = 60` → `_es_aprobado` retorna `False` (borde de imprecisión upstream).
- [ ] 2.6 TRIANGULATE — Agregar test con `nota_numerica = Decimal("60.0001")` con `umbral_pct = 60` → `_es_aprobado` retorna `True`.
- [ ] 2.7 REFACTOR — Revisar naming y extracción de constantes si aplica; confirmar todos los tests siguen verdes.

## 3. Fix resolución de umbral por `asignacion_id` (TDD)

- [ ] 3.1 RED — Escribir test unitario de `_get_umbral_defaults`: cuando se pasa `asignacion_id` con un `UmbralMateria` existente, retorna `(umbral_pct, valores_aprobatorios)` de esa asignación específica — no la del fallback LIMIT 1.
- [ ] 3.2 RED — Escribir test de integración de `calcular_atrasados`: con dos asignaciones (DocA umbral=60, DocB umbral=70), llamar con `asignacion_id=docA` y verificar que los alumnos se evalúan con umbral 60.
- [ ] 3.3 GREEN — Modificar `_get_umbral_defaults` en `backend/app/services/analisis_service.py`: agregar parámetro `asignacion_id: uuid.UUID | None = None`. Si está presente, consultar `self._repo.get_umbral_by_asignacion(asignacion_id)` directamente y retornar su umbral (o defaults si no existe). Si es `None`, ejecutar la lógica legacy existente sin cambios.
- [ ] 3.4 GREEN — Modificar `calcular_atrasados` en el mismo archivo: agregar parámetro `asignacion_id: uuid.UUID | None = None` y propagarlo a `_get_umbral_defaults(materia_id, cohorte_id, asignacion_id=asignacion_id)`.
- [ ] 3.5 GREEN — Ejecutar los tests de los pasos 3.1 y 3.2; confirmar que pasan.
- [ ] 3.6 TRIANGULATE — Agregar test: llamar `calcular_atrasados` sin `asignacion_id` → comportamiento legacy preservado (retorna lista correcta sin romper).
- [ ] 3.7 TRIANGULATE — Agregar test: `asignacion_id` pasado pero sin `UmbralMateria` configurado → usa defaults (`umbral_pct=60`).
- [ ] 3.8 REFACTOR — Actualizar docstring de `_get_umbral_defaults` y `calcular_atrasados` para documentar el comportamiento del parámetro opcional y el fallback legacy.

## 4. Actualizar el router

- [ ] 4.1 Modificar `backend/app/api/v1/routers/analisis.py` endpoint `GET /atrasados`: agregar `asignacion_id: uuid.UUID | None = Query(default=None)` como parámetro y pasarlo a `service.calcular_atrasados(materia_id, cohorte_id, asignacion_id=asignacion_id)`.
- [ ] 4.2 Verificar que el endpoint sigue siendo retrocompatible: llamadas sin `asignacion_id` funcionan igual que antes.

## 5. Verificación final

- [ ] 5.1 Ejecutar suite completa de tests de analisis; confirmar que todos los tests existentes siguen verdes (safety net del paso 1.1) más los nuevos tests pasan.
- [ ] 5.2 Revisar cobertura: los nuevos tests deben cubrir los 4 escenarios del scope (umbral exacto, justo debajo, múltiples docentes, fallback sin asignacion_id).
- [ ] 5.3 Confirmar que no hay `any`, `# type: ignore`, ni comparaciones `Decimal >= int` sin normalizar en los archivos modificados.
