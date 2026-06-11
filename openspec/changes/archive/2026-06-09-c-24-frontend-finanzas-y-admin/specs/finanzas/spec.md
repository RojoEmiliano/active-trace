## ADDED Requirements

### Requirement: liquidaciones-page

**What**: Página principal del módulo FINANZAS — liquidaciones del período.

**Ruta**: `/liquidaciones`

**Componente**: `LiquidacionesPage`

**UI**:
- Filtros en cabecera: select `cohorte_id` + input `periodo` (AAAA-MM). Query habilitada solo cuando ambos están seteados.
- 5 KPI cards: Total General / Total NEXO / Total Facturantes / Docentes Liquidados / Docentes Facturantes
- Tabla de docentes: nombre (usuario_id), rol, monto_base, monto_plus, total, es_nexo (badge), excluido_por_factura (badge), estado
- Botón "Calcular" (POST /calcular) — deshabilitado si ya hay registros cerrados
- Botón "Cerrar período" (POST /cerrar) — sólo visible si hay liquidaciones abiertas
- Links: "Ver grilla salarial" → `/liquidaciones/grilla`, "Ver historial" → `/liquidaciones/historial`

**Endpoints usados**:
- `GET /api/v1/liquidaciones?cohorte_id=&periodo=`
- `GET /api/v1/liquidaciones/kpis?cohorte_id=&periodo=`
- `POST /api/v1/liquidaciones/calcular`
- `POST /api/v1/liquidaciones/cerrar`
- `GET /api/v1/admin/cohortes` (para poblar el select de cohortes)

**Guard**: `liquidaciones:ver`

---

### Requirement: grilla-salarial-page

**What**: ABM de SalarioBase y SalarioPlus.

**Ruta**: `/liquidaciones/grilla`

**Componente**: `GrillaSalarialPage`

**UI**:
- Dos tabs: "Salario Base" | "Plus"
- Tab Salario Base: tabla (id, rol, monto, desde, hasta) + form create: rol (select PROFESOR/TUTOR/NEXO/COORDINADOR), monto, desde, hasta (opcional). Acciones: editar (PATCH), eliminar (DELETE soft)
- Tab Plus: tabla (id, grupo, rol, descripcion, monto, desde, hasta) + form create. Acciones: editar, eliminar

**Endpoints usados**:
- `GET/POST/PATCH/DELETE /api/v1/liquidaciones/grilla/base`
- `GET/POST/PATCH/DELETE /api/v1/liquidaciones/grilla/plus`

**Guard**: `liquidaciones:configurar-salarios`

---

### Requirement: facturas-page

**What**: Gestión de comprobantes de docentes facturantes.

**Ruta**: `/liquidaciones/facturas`

**Componente**: `FacturasPage`

**UI**:
- Filtros: usuario_id (input), periodo (input AAAA-MM), estado (select pendiente/abonada)
- Tabla: docente (usuario_id), periodo, detalle, monto, estado (badge), abonada_at
- Acciones por fila: "Marcar abonada" (PATCH estado→abonada, solo si pendiente), "Eliminar" (DELETE, solo si pendiente)
- Botón "Nueva factura" abre formulario inline: usuario_id, periodo, detalle, monto (opcional)

**Endpoints usados**:
- `GET/POST /api/v1/facturas`
- `PATCH /api/v1/facturas/{id}/estado`
- `DELETE /api/v1/facturas/{id}`

**Guard**: `facturas:gestionar`

---

### Requirement: historial-liquidaciones-page

**What**: Historial de períodos cerrados.

**Ruta**: `/liquidaciones/historial`

**Componente**: `HistorialPage`

**UI**:
- Filtro: select `cohorte_id`
- Tabla: periodo, estado (badge), total_consolidado, cerrada_at
- Sin acciones (solo lectura)

**Endpoints usados**:
- `GET /api/v1/liquidaciones/historial?cohorte_id=`
- `GET /api/v1/admin/cohortes`

**Guard**: `liquidaciones:ver`
