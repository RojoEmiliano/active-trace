# Design — panel-alumno-mis-notas

## Decisiones de diseño

### D1 — Lookup por `email_lookup_hash`, no por `usuario_id`
El `EntradaPadron` no tiene FK a `Usuario`. El vínculo es por `email_lookup_hash` (HMAC del email). Se usa `current_user.email_lookup_hash` desde la sesión — nunca un parámetro externo.

### D2 — Sin permiso extra: solo `get_current_user`
El alumno accede a su propia información. No requiere ningún permiso adicional (`coloquios:reservar`, `atrasados:ver`, etc.). La identidad JWT es suficiente como gate.

### D3 — Permiso de menú reutilizado: `coloquios:reservar`
Para no crear una nueva entrada en la tabla de permisos (migraciones), la ruta `/mis-notas` se gatéa con el permiso existente `coloquios:reservar` que todos los ALUMNOs tienen.

### D4 — Agregación en el servicio, no en el repo
El servicio llama al repo por `(email_hash)`, itera los resultados y agrega calificaciones por materia. No se hace JOIN complejo en SQL para mantener el repo simple.

## Flujo de datos
```
JWT → current_user.email_lookup_hash
  → EntradaPadronRepository.list_all_by_hash_with_version()
      → [(EntradaPadron, VersionPadron), ...]
      → por cada par: Materia, Cohorte (session.get), Calificacion (query)
  → SituacionAlumnoSchema { nombre, apellidos, materias: [MateriaAlumnoItem] }
```

## Archivos creados
- `backend/app/schemas/alumno.py`
- `backend/app/services/alumno_service.py`
- `backend/app/api/v1/routers/alumnos.py`
- `backend/app/repositories/entrada_padron_repo.py` (método agregado)
- `backend/tests/test_alumnos_router.py`
- `frontend/src/features/alumno/services/alumnoService.ts`
- `frontend/src/features/alumno/hooks/useAlumno.ts`
- `frontend/src/features/alumno/pages/MiSituacionPage.tsx`
