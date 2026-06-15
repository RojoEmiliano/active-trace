# Design: fix-importar-calificaciones-confirmar

**Phase**: design | **Governance**: BAJO | **Status**: designed

---

## Architecture approach

El fix sigue el patrón existente del módulo `comision`: service function → TanStack Query mutation hook → página React. No se introduce ningún patrón nuevo. El único punto no obvio es la serialización de `actividades[]` como query params repetidos (no como body JSON), que es lo que el endpoint backend espera.

El backend real (verificado en `backend/app/api/v1/routers/calificaciones.py` líneas 33–63):
```
POST /api/v1/calificaciones/importar
  ?materia_id=<uuid>
  &asignacion_id=<uuid>
  &confirmar=true
  &actividades=Act1&actividades=Act2&...
```
Retorna `CalificacionCargarResponse { importadas: int }` con status 201.

**Resolución del riesgo `asignacion_id`**: `ImportarCalificacionesPage` usa `useParams<{ materiaId: string }>()`. El route en `router.tsx` es `/comision/:materiaId/importar`. La página no tiene `asignacion_id` en su estado actual. Sin embargo, el Paso 1 (upload preview) llama a `POST /api/v1/calificaciones/importar?confirmar=false` que también requiere `asignacion_id`. Esto significa que `asignacion_id` debe obtenerse desde el punto de entrada a la página — o bien como route param adicional, o bien como parte del resultado del preview. Se debe verificar si el preview response incluye el `asignacion_id` que fue usado. Si no, se necesita un segundo route param en la URL o un contexto de comisión. El agente de apply debe verificar el schema de `CalificacionPreview` antes de implementar.

---

## Component / data-flow map

```
ImportarCalificacionesPage
  ├── Paso 1: useImportarCalificaciones (existente, funciona)
  │     └── importarCalificaciones() → POST /api/v1/calificaciones/importar?confirmar=false
  │
  └── Paso 2: useConfirmarImportacion (NUEVO)
        └── confirmarImportacion() → POST /api/v1/calificaciones/importar?confirmar=true
              ← CalificacionCargarResponse { importadas: number }
              → navigate(/comision/${materiaId}/atrasados)
```

---

## Implementation details

### 1. `frontend/src/features/comision/types/index.ts`

Agregar al final (antes de los tipos exportados):

```typescript
export const calificacionCargarResponseSchema = z.object({
  importadas: z.number().int().nonnegative(),
});

export type CalificacionCargarResponse = z.infer<typeof calificacionCargarResponseSchema>;
```

### 2. `frontend/src/features/comision/services/calificacionesService.ts`

Agregar función:

```typescript
interface ConfirmarImportacionParams {
  materiaId: string;
  asignacionId: string;
  actividades: string[];
}

export async function confirmarImportacion(
  params: ConfirmarImportacionParams
): Promise<CalificacionCargarResponse> {
  // actividades[] deben ir como query params repetidos, no como array JSON
  const searchParams = new URLSearchParams({
    materia_id: params.materiaId,
    asignacion_id: params.asignacionId,
    confirmar: "true",
  });
  params.actividades.forEach((a) => searchParams.append("actividades", a));

  const { data } = await apiClient.post<unknown>(
    `/api/v1/calificaciones/importar?${searchParams.toString()}`
  );

  return calificacionCargarResponseSchema.parse(data);
}
```

**Nota**: el `file` no va en el body de la confirmación — el endpoint con `confirmar=true` solo necesita los query params con las actividades seleccionadas. El backend persiste los datos del archivo del Paso 1. Verificar este supuesto contra `calificacion_service.py` antes de implementar.

### 3. `frontend/src/features/comision/hooks/useConfirmarImportacion.ts` (archivo nuevo)

```typescript
import { useMutation } from "@tanstack/react-query";
import { confirmarImportacion } from "../services/calificacionesService";
import type { CalificacionCargarResponse } from "../types";

interface ConfirmarVariables {
  materiaId: string;
  asignacionId: string;
  actividades: string[];
}

export function useConfirmarImportacion() {
  return useMutation<CalificacionCargarResponse, Error, ConfirmarVariables>({
    mutationFn: (vars) => confirmarImportacion(vars),
  });
}
```

### 4. `frontend/src/features/comision/pages/ImportarCalificacionesPage.tsx`

Cambios:
1. Importar `useNavigate` de `react-router-dom`.
2. Importar `useConfirmarImportacion`.
3. Agregar `const navigate = useNavigate()`.
4. Agregar `const confirmarMutation = useConfirmarImportacion()`.
5. Reemplazar `handleConfirmar()` (líneas 40–45):

```typescript
async function handleConfirmar() {
  if (selectedActividades.length === 0 || !materiaId) return;
  try {
    const result = await confirmarMutation.mutateAsync({
      materiaId,
      asignacionId: asignacionId, // obtener de donde esté disponible
      actividades: selectedActividades,
    });
    // Mostrar feedback brevemente y redirigir
    navigate(`/comision/${materiaId}/atrasados`);
  } catch {
    // confirmarMutation.isError ya es true — el JSX muestra el error
  }
}
```

6. En el JSX del botón "Confirmar importación": agregar `disabled={confirmarMutation.isPending || selectedActividades.length === 0}` y texto condicional `{confirmarMutation.isPending ? "Confirmando..." : "Confirmar importación (N actividades)"}`.
7. Agregar bloque de error: `{confirmarMutation.isError && <p className="mt-2 text-sm text-red-600">Error al confirmar. Intentá de nuevo.</p>}`.

---

## Verification

```bash
# Verificar TypeScript compila sin errores
cd frontend && npx tsc --noEmit

# Test manual: subir archivo → seleccionar actividades → confirmar
# Debe: 1) spinner en botón, 2) request al backend, 3) redirigir a /atrasados
# Network tab: POST /api/v1/calificaciones/importar?confirmar=true&... → 201

# Verificar que el alert() viejo NO aparece
grep -n "alert(" frontend/src/features/comision/pages/ImportarCalificacionesPage.tsx
# → debe devolver 0 matches
```
