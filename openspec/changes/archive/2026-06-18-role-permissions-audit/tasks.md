# Tasks: role-permissions-audit

## Backend

- [x] **T-01** Migración 031: soft-delete de `auditoria:ver` para COORDINADOR
  - Archivo: `backend/alembic/versions/20260618_0005_031_coordinador_quitar_auditoria_ver.py`
  - Revision: `d1e2f3a4b5c6`, down_revision: `c0d1e2f3a4b5`

- [x] **T-02** Migración 032: soft-delete de `guardias:ver` para TUTOR
  - Archivo: `backend/alembic/versions/20260618_0006_032_tutor_quitar_guardias_ver.py`
  - Revision: `e2f3a4b5c6d7`, down_revision: `d1e2f3a4b5c6`

- [x] **T-03** Aplicar migraciones pendientes (`alembic upgrade head`)
  - Verificado: TUTOR quedó con 5 permisos (sin `guardias:ver`)

- [x] **T-04** Seed: insertar asignación de Fernando (TUTOR) con materia
  - Materia: Programación Avanzada, Cohorte: 2026-S1, Carrera: Ingeniería en Sistemas

## Frontend

- [x] **T-05** `ComisionHubPage.tsx`: importar `useSession`, agregar guards por permiso
  - `puedeImportar = permissions.includes("calificaciones:importar")`
  - `puedeComunicar = permissions.includes("comunicacion:enviar")`
  - Botones "Importar calificaciones", "Config. umbral" condicionados a `puedeImportar`
  - Botón "Comunicar atrasos" condicionado a `puedeComunicar`

- [x] **T-06** `TablaAtrasadosPage.tsx`: ocultar botón "Comunicar (N)" sin permiso
  - Condición: `puedeComunicar && selectedIds.length > 0`
  - Pasar `selectable={puedeComunicar}` a `AlumnoTable`

- [x] **T-07** `AlumnoTable.tsx`: agregar prop `selectable?: boolean`
  - `selectable = true` por defecto (sin breaking change para otros usos)
  - Cuando `false`: oculta `<th>` de checkbox, oculta `<td>` de checkbox por fila,
    elimina `cursor-pointer` y `onClick` de las filas
