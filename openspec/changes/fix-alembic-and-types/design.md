## Context

El codebase acumula cinco deudas técnicas mecánicas independientes entre sí:

1. **Alembic bifurcado**: las migraciones `009_liquidaciones` y `009_coloquios` generan dos heads; el merge se hace en `016`. `alembic upgrade head` (singular) falla en ambiente limpio porque SQLAlchemy requiere `heads` (plural) cuando hay más de un head activo. Actualmente no hay documentación de esto en el repo.

2. **Naming `020_` duplicado**: `20260615_2100_020_fix_email_uniqueness_per_tenant.py` y `20260616_0001_020_materia_categoria.py` comparten el prefijo numérico `020_`. Los `revision` IDs internos son únicos (`e0f1a2b3c4d5` y otro), por lo que la cadena Alembic funciona, pero el naming es confuso y viola la convención de prefijos únicos del repo.

3. **`Mapped[float]` en columnas `Numeric`**: SQLAlchemy 2.0 con `Numeric` devuelve `Decimal` en runtime, pero el hint dice `float`. Hay 5 columnas afectadas (`SalarioBase.monto`, `SalarioPlus.monto`, `Liquidacion.monto_base`, `Liquidacion.monto_plus`, `Liquidacion.total`). Esto produce discrepancias entre el tipo declarado y el tipo real, interfiere con mypy/pyright y puede causar bugs al operar matemáticamente con los valores.

4. **`Mapped[object]` en columnas de fecha**: cinco columnas en tres modelos (`encuentros.py`, `guardia.py`, `audit_log.py`) usan `Mapped[object]` o `Mapped[object | None]` donde deberían usarse `Mapped[date]`, `Mapped[date | None]` o `Mapped[datetime]`. El tipo correcto depende del tipo de columna SQL: `Date` → `date`, `DateTime` → `datetime`.

5. **Dead code en `liquidacion_service.py`**: en el método `get_historial()` (líneas ~374-382), hay un `stmt = select(Asignacion.cohorte_id).where(...).limit(1)` construido pero nunca ejecutado (ni con `await session.execute(stmt)`). El método continúa usando `stmt2` para la query real. El bloque `stmt` es código muerto que confunde.

## Goals / Non-Goals

**Goals:**
- Documentar el comando correcto `alembic upgrade heads` en los puntos de entrada del setup del proyecto (README y/o script del contenedor)
- Eliminar la ambigüedad de naming renombrando el archivo de migración `020_materia_categoria.py` a `021_materia_categoria.py`
- Alinear los type hints de columnas monetarias con el tipo real que devuelve SQLAlchemy (`Decimal`)
- Alinear los type hints de columnas de fecha con los tipos reales (`date`, `datetime`)
- Eliminar el bloque de código muerto en `liquidacion_service.py`

**Non-Goals:**
- Cambiar la lógica de negocio del módulo de liquidaciones
- Modificar los `revision` IDs internos de ninguna migración
- Cambiar el contenido de los archivos de migración renombrados
- Introducir migraciones de schema (este change es 100% de código y documentación)
- Agregar tests (las correcciones son de tipos; la cobertura existente sigue válida)

## Decisions

### Fix 1 — Comando `alembic upgrade heads`

**Decisión**: documentar en `README.md` (sección de setup / primeros pasos) y en el `Makefile` (si existe un target `db-migrate`) el uso de `alembic upgrade heads`. Si hay un script de entrypoint del contenedor (`docker-compose` o `entrypoint.sh`) que ejecuta `alembic upgrade head`, reemplazarlo por `heads`.

**Alternativa descartada**: crear una migración de merge adicional para reducir los heads a uno. Se descarta porque la bifurcación ya tiene merge en `016` y está funcionando — el problema es solo de documentación.

**Por qué `heads` y no un merge**: la cadena ya converge. El problema es que `head` singular falla cuando hay más de un head en el historial aunque tengan merge. La forma correcta para este repo es usar `heads` siempre, o bien `head` solo si todos los scripts están linealmente conectados sin bifurcación.

### Fix 2 — Renombrar `020_materia_categoria.py` → `021_materia_categoria.py`

**Decisión**: renombrar solo el nombre del archivo en el filesystem. El contenido interno (incluyendo `revision`, `down_revision`, docstring) no se toca.

**Por qué solo el nombre**: Alembic resuelve la cadena por `revision` ID, no por nombre de archivo. El nombre del archivo es convención del equipo, no parte del grafo de Alembic. El cambio es seguro y puramente cosmético desde el punto de vista de Alembic.

**Riesgo**: si algún script externo referencia el nombre de archivo literal, fallará. Se verifica con `grep -r "020_materia_categoria"` antes de renombrar.

### Fix 3 — `Mapped[float]` → `Mapped[Decimal]`

**Decisión**: cambiar las 5 columnas afectadas en `liquidacion.py`. Agregar `from decimal import Decimal` al inicio del archivo. Verificar en `liquidacion_service.py` si hay llamadas `Decimal(str(campo))` que compensaban el tipo incorrecto y simplificarlas a `campo` directo (ya es `Decimal`).

**Por qué no usar `float`**: `Numeric(12,2)` en PostgreSQL + SQLAlchemy 2.0 siempre devuelve `Decimal`. Usar `float` como hint es técnicamente incorrecto y puede causar pérdida de precisión si se opera con el valor como float.

### Fix 4 — `Mapped[object]` → tipos concretos de fecha

**Decisión**: mapear cada columna al tipo Python correcto según el tipo SQL:
- `Date` → `date` (importar `from datetime import date`)
- `DateTime(timezone=True)` → `datetime` (importar `from datetime import datetime`)
- Columnas nullable → `date | None`, `datetime | None`

Archivos afectados:
- `encuentros.py:79` → `Mapped[date | None]` (`Date`, nullable)
- `encuentros.py:85` → `Mapped[date | None]` (`Date`, nullable)
- `encuentros.py:134` → `Mapped[datetime]` (`DateTime(timezone=True)`, not null)
- `guardia.py:60` → `Mapped[datetime]` (`DateTime(timezone=True)`, not null)
- `audit_log.py:130` → `Mapped[datetime]` (`DateTime(timezone=True)`, not null)

### Fix 5 — Dead code en `liquidacion_service.py`

**Decisión**: eliminar el bloque `stmt = select(Asignacion.cohorte_id).where(...).limit(1)` completo (líneas ~374-382). El método usa `stmt2` para la query real; `stmt` nunca se ejecuta.

**Verificación previa**: confirmar que `stmt` no se usa como base para `stmt2` (no es así — `stmt2` es un `select(...)` independiente).

## Risks / Trade-offs

- **Fix 2 — rename en entornos con caché de pyc**: Python cachea `.pyc` por nombre. Si hay un entorno que importa el módulo de migración directamente (raro para Alembic), puede necesitar invalidar el caché. Mitigación: el rename es trivial; si hay `.pyc` desactualizados, `find . -name "*.pyc" -delete` los limpia.
- **Fix 3 — Decimal en servicios**: si algún código del servicio asume que el tipo es `float` y hace operaciones que `Decimal` no soporta directamente (ej. comparaciones con literales `float` sin `Decimal(...)`), puede romper en runtime. Mitigación: buscar todos los usos de las columnas afectadas en servicios y ajustar si es necesario.
- **Fix 4 — imports en modelos**: `encuentros.py` probablemente ya importa `date`/`datetime` dado que ya usa `Mapped[date]` en otras columnas; verificar antes de agregar import duplicado.

## Migration Plan

No hay migración de schema. El despliegue de este change es:
1. Renombrar el archivo de migración (`git mv`)
2. Aplicar los cambios de código
3. Correr los tests existentes para confirmar que nada se rompió
4. Actualizar la documentación

Rollback: `git revert` del commit es suficiente — no hay DDL que deshacer.
