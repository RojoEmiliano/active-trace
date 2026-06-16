## ADDED Requirements

### Requirement: Alembic upgrade command documented as heads
La documentación del proyecto y los scripts de setup SHALL instruir a usar
`alembic upgrade heads` (plural) para aplicar todas las migraciones, dado que
la cadena contiene una bifurcación resuelta por un merge point.

#### Scenario: Setup en ambiente limpio con bifurcación
- **WHEN** un desarrollador sigue el README o el script de entrypoint del contenedor para aplicar migraciones
- **THEN** el comando documentado es `alembic upgrade heads` y se ejecuta sin errores en un ambiente limpio

### Requirement: Naming único de prefijo numérico en migraciones
Cada archivo de migración SHALL tener un prefijo numérico único dentro del
directorio `backend/alembic/versions/`. No puede haber dos archivos con el
mismo prefijo numérico (ej: dos archivos con `020_`).

#### Scenario: Verificación de unicidad de prefijo
- **WHEN** se lista el directorio `backend/alembic/versions/` y se extraen los prefijos numéricos de cada nombre de archivo
- **THEN** no existe ningún prefijo numérico duplicado entre los archivos presentes

### Requirement: Type hints de columnas monetarias alineados con el tipo runtime
Las columnas de tipo `Numeric(12,2)` en los modelos SQLAlchemy SHALL declarar
`Mapped[Decimal]` (no `Mapped[float]`), alineando el hint con el tipo real
que devuelve el ORM en runtime.

#### Scenario: Tipo de SalarioBase.monto
- **WHEN** se lee la anotación de tipo de `SalarioBase.monto` en `liquidacion.py`
- **THEN** la anotación es `Mapped[Decimal]`

#### Scenario: Tipo de SalarioPlus.monto
- **WHEN** se lee la anotación de tipo de `SalarioPlus.monto` en `liquidacion.py`
- **THEN** la anotación es `Mapped[Decimal]`

#### Scenario: Tipos de Liquidacion (monto_base, monto_plus, total)
- **WHEN** se leen las anotaciones de `Liquidacion.monto_base`, `Liquidacion.monto_plus` y `Liquidacion.total`
- **THEN** las tres son `Mapped[Decimal]`

#### Scenario: Import de Decimal presente en liquidacion.py
- **WHEN** se revisa el bloque de imports de `backend/app/models/liquidacion.py`
- **THEN** aparece `from decimal import Decimal`

### Requirement: Type hints de columnas de fecha alineados con el tipo runtime
Las columnas de tipo `Date` y `DateTime` en los modelos SQLAlchemy SHALL
declarar `Mapped[date]`, `Mapped[date | None]` o `Mapped[datetime]` según
corresponda, eliminando el uso de `Mapped[object]` o `Mapped[object | None]`.

#### Scenario: Columnas de fecha en encuentros.py
- **WHEN** se leen las anotaciones de las columnas `fecha_inicio`, `fecha_unica` y `fecha_hora` en `encuentros.py`
- **THEN** `fecha_inicio` y `fecha_unica` son `Mapped[date | None]` y `fecha_hora` es `Mapped[datetime]`

#### Scenario: Columna de fecha en guardia.py
- **WHEN** se lee la anotación de `fecha_hora` en `guardia.py`
- **THEN** la anotación es `Mapped[datetime]`

#### Scenario: Columna de fecha en audit_log.py
- **WHEN** se lee la anotación de `fecha_hora` en `audit_log.py`
- **THEN** la anotación es `Mapped[datetime]`

### Requirement: Ausencia de código muerto en liquidacion_service.py
El método `get_historial` de `LiquidacionService` SHALL NOT contener sentencias
`select(...)` construidas pero nunca ejecutadas.

#### Scenario: Bloque stmt sin ejecutar eliminado
- **WHEN** se inspecciona el método `get_historial` en `liquidacion_service.py`
- **THEN** no existe ninguna variable `stmt` construida con `select(...)` que no sea ejecutada con `await session.execute()`
