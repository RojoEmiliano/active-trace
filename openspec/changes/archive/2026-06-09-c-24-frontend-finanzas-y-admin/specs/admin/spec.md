## ADDED Requirements

### Requirement: carreras-page

**What**: ABM de carreras del tenant.

**Ruta**: `/admin/carreras`

**Componente**: `CarrerasPage`

**UI**:
- Tabla: codigo, nombre, estado (badge activa/inactiva), acciones (editar, cambiar estado)
- Formulario create/edit: codigo (input), nombre (input), estado (select)
- Soft delete vía cambio de estado a inactiva (no hay DELETE real)

**Endpoints usados**:
- `GET /api/v1/admin/carreras`
- `POST /api/v1/admin/carreras`
- `PATCH /api/v1/admin/carreras/{id}`

**Guard**: `usuarios:ver` (admin)

---

### Requirement: cohortes-page

**What**: ABM de cohortes del tenant.

**Ruta**: `/admin/cohortes`

**Componente**: `CohortesPage`

**UI**:
- Filtro: select `carrera_id`
- Tabla: nombre, anio, vig_desde, vig_hasta, estado (badge), carrera
- Formulario create/edit: carrera_id (select), nombre, anio, vig_desde, vig_hasta (opcional), estado

**Endpoints usados**:
- `GET /api/v1/admin/cohortes?carrera_id=`
- `POST /api/v1/admin/cohortes`
- `PATCH /api/v1/admin/cohortes/{id}`
- `GET /api/v1/admin/carreras`

**Guard**: `usuarios:ver`

---

### Requirement: materias-page

**What**: ABM de materias del catálogo del tenant.

**Ruta**: `/admin/materias`

**Componente**: `MateriasPage`

**UI**:
- Tabla: codigo, nombre, estado (badge)
- Formulario create/edit: codigo, nombre, estado
- Acciones: editar, cambiar estado

**Endpoints usados**:
- `GET /api/v1/admin/materias`
- `POST /api/v1/admin/materias`
- `PATCH /api/v1/admin/materias/{id}`

**Guard**: `usuarios:ver`

---

### Requirement: usuarios-page

**What**: Lista de usuarios del tenant con gestión de estado.

**Ruta**: `/admin/usuarios`

**Componente**: `UsuariosPage`

**UI**:
- Filtros: busqueda (nombre/email), estado (activo/inactivo)
- Tabla: nombre, email, estado (badge), facturador (chip), created_at
- Acción por fila: cambiar estado activo ↔ inactivo

**Endpoints usados**:
- `GET /api/v1/admin/usuarios?estado=&search=`
- `PATCH /api/v1/admin/usuarios/{id}/estado`

**Guard**: `usuarios:ver`

---

### Requirement: auditoria-page

**What**: Log de auditoría con filtros.

**Ruta**: `/admin/auditoria`

**Componente**: `AuditoriaPage`

**UI**:
- Filtros: fecha_desde (date input), fecha_hasta (date input), accion (input libre), usuario_id (input)
- Tabla: fecha_hora, actor_id, accion, detalle (truncado con expandir), filas_afectadas, ip
- Sin acciones (append-only, solo lectura)

**Endpoints usados**:
- `GET /api/v1/auditoria?fecha_desde=&fecha_hasta=&accion=&usuario_id=`

**Guard**: `auditoria:ver`
