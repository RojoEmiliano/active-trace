# Design: role-permissions-audit

## Decisiones de diseño

### D-01 — Migraciones idempotentes para permisos

Mismo patrón que migraciones 028–030: `UPDATE rol_permiso SET deleted_at = now()` con
`WHERE deleted_at IS NULL`. El upgrade es un soft-delete, el downgrade re-inserta con
`ON CONFLICT DO NOTHING`. Las migraciones son seguras de re-ejecutar.

### D-02 — Gating de UI por `useSession().permissions`

Los permisos del usuario autenticado ya viven en el contexto de sesión (`useSession()`).
No hay fetch adicional — se lee el array `permissions` que viene del JWT decodificado.

Permisos chequeados en frontend:
- `calificaciones:importar` → habilita "Importar calificaciones" y "Config. umbral"
- `comunicacion:enviar` → habilita "Comunicar atrasos" y el botón "Comunicar (N)"

### D-03 — Prop `selectable` en AlumnoTable

La tabla de atrasados tiene dos modos de uso:
1. **Con selección** (PROFESOR, COORDINADOR): checkboxes + click en fila + botón Comunicar
2. **Solo lectura** (TUTOR): tabla informativa sin interacción

En lugar de duplicar el componente, se agrega una prop `selectable?: boolean` (default `true`)
que controla la columna de checkboxes, el handler de click y el estado de selección.
El padre (`TablaAtrasadosPage`) pasa `selectable={puedeComunicar}`.

### D-04 — Seed directo en DB para Fernando (TUTOR)

Los datos de test se insertaron directamente via SQL en lugar de crear una migración,
porque son datos de entorno de development sin impacto en producción ni en el schema.
El INSERT es idempotente en la práctica (no hay UNIQUE constraint en asignaciones que
lo rechace, pero el dedup de migration 030 garantiza limpieza si se re-seedea).

## Flujo de permisos post-fix

```
TUTOR
  ├── guardias:registrar    → ve SUS guardias, puede registrar
  ├── atrasados:ver         → ve alumnos atrasados (tabla sin checkboxes)
  ├── avisos:confirmar      → puede confirmar avisos
  ├── encuentros:gestionar  → puede gestionar encuentros
  └── entregas:ver          → puede ver entregas

COORDINADOR
  ├── equipos:asignar       → gestión de equipos docentes
  ├── avisos:publicar       → publica avisos
  ├── atrasados:ver         → monitor de atrasados
  ├── calificaciones:importar → importa calificaciones y configura umbrales
  ├── comunicacion:enviar   → comunica a alumnos
  └── guardias:ver          → ve todas las guardias del tenant
  (auditoria:ver → REMOVIDO: scope D-03 siempre vacío para COORDINADOR)
```

## Archivos modificados

| Archivo | Tipo de cambio |
|---------|---------------|
| `backend/alembic/versions/20260618_0005_031_coordinador_quitar_auditoria_ver.py` | Nueva migración |
| `backend/alembic/versions/20260618_0006_032_tutor_quitar_guardias_ver.py` | Nueva migración |
| `frontend/src/features/comision/pages/ComisionHubPage.tsx` | Gating de botones |
| `frontend/src/features/comision/pages/TablaAtrasadosPage.tsx` | Gating de botón Comunicar |
| `frontend/src/features/comision/components/AlumnoTable.tsx` | Prop selectable |
