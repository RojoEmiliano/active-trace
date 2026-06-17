## 1. Documentar comando Alembic correcto

- [x] 1.1 Buscar todas las ocurrencias de `alembic upgrade head` (singular) en el repo: README, Makefile, docker-compose, scripts de entrypoint y CI
- [x] 1.2 Reemplazar `alembic upgrade head` por `alembic upgrade heads` en cada lugar encontrado
- [x] 1.3 Agregar nota en README (sección de setup/migraciones) explicando la bifurcación de cadena y por qué se usa `heads`

## 2. Renombrar migración con prefijo duplicado

- [x] 2.1 Verificar que ningún script ni archivo referencia el nombre literal `020_materia_categoria.py` (`grep -r "020_materia_categoria"` en el repo)
- [x] 2.2 Renombrar `backend/alembic/versions/20260616_0001_020_materia_categoria.py` → `20260616_0001_021_materia_categoria.py` (solo nombre de archivo, sin tocar el contenido interno)
- [x] 2.3 Verificar que la cadena Alembic sigue válida: `alembic history` no muestra errores

## 3. Corregir Mapped[float] → Mapped[Decimal] en liquidacion.py

- [x] 3.1 Agregar `from decimal import Decimal` en el bloque de imports de `backend/app/models/liquidacion.py`
- [x] 3.2 Cambiar `monto: Mapped[float]` → `Mapped[Decimal]` en `SalarioBase` (línea ~76)
- [x] 3.3 Cambiar `monto: Mapped[float]` → `Mapped[Decimal]` en `SalarioPlus` (línea ~135)
- [x] 3.4 Cambiar `monto_base: Mapped[float]` → `Mapped[Decimal]` en `Liquidacion` (línea ~213)
- [x] 3.5 Cambiar `monto_plus: Mapped[float]` → `Mapped[Decimal]` en `Liquidacion` (línea ~218)
- [x] 3.6 Cambiar `total: Mapped[float]` → `Mapped[Decimal]` en `Liquidacion` (línea ~224)
- [x] 3.7 Buscar en `backend/app/services/liquidacion_service.py` usos de `Decimal(str(campo_monetario))` que compensaban el tipo float; simplificarlos si el campo ya devuelve `Decimal` directamente

## 4. Corregir Mapped[object] → tipos concretos de fecha

- [x] 4.1 Verificar imports de `date`/`datetime` en `backend/app/models/encuentros.py`; agregar si faltan
- [x] 4.2 Cambiar `fecha_inicio: Mapped[object | None]` → `Mapped[date | None]` en `encuentros.py` (línea ~79)
- [x] 4.3 Cambiar `fecha_unica: Mapped[object | None]` → `Mapped[date | None]` en `encuentros.py` (línea ~85)
- [x] 4.4 Cambiar `fecha_hora: Mapped[object]` → `Mapped[datetime]` en `encuentros.py` (línea ~134)
- [x] 4.5 Verificar imports de `datetime` en `backend/app/models/guardia.py`; agregar si falta
- [x] 4.6 Cambiar `fecha_hora: Mapped[object]` → `Mapped[datetime]` en `guardia.py` (línea ~60)
- [x] 4.7 Verificar imports de `datetime` en `backend/app/models/audit_log.py`; agregar si falta
- [x] 4.8 Cambiar `fecha_hora: Mapped[object]` → `Mapped[datetime]` en `audit_log.py` (línea ~130)

## 5. Eliminar dead code en liquidacion_service.py

- [x] 5.1 Confirmar que `stmt` (bloque `select(Asignacion.cohorte_id)...`) en `get_historial` no se usa como base para `stmt2` ni en ninguna otra expresión posterior
- [x] 5.2 Eliminar el bloque `stmt = select(...).where(...).limit(1)` completo (líneas ~374-382) de `liquidacion_service.py`
- [x] 5.3 Verificar que el método `get_historial` sigue pasando los tests existentes tras la eliminación

## 6. Verificación final

- [x] 6.1 Correr `python -m pytest backend/tests/ -x -q` y confirmar que todos los tests existentes siguen en verde
- [x] 6.2 Correr `mypy backend/app/models/liquidacion.py backend/app/models/encuentros.py backend/app/models/guardia.py backend/app/models/audit_log.py` (si mypy está configurado) y verificar que no hay errores de tipo
