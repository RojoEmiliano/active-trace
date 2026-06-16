# Design: padron-import-ui

**Phase**: design | **Governance**: BAJO | **Status**: designed

---

## Architecture approach

Feature-based module siguiendo el patrón dominante del frontend: `features/padron/{types,services,hooks,pages}`. No se introduce ningún patrón nuevo — el módulo `comision` es la referencia exacta.

El flujo de la página es análogo al de `ImportarCalificacionesPage`:
1. Seleccionar cohorte + materia (dropdowns).
2. Subir CSV → llamar a `?confirmar=false` → mostrar preview (N alumnos detectados).
3. Confirmar → llamar a `?confirmar=true` → feedback de éxito.
4. Botón adicional "Sincronizar con Moodle" → `POST /api/v1/padron/sync-moodle` (independiente del flujo CSV).

Todos los permisos se manejan con `RequireAuth permission="padron:cargar"` en el router — la página no verifica permisos internamente.

---

## Component / data-flow map

```
/padron/importar  (RequireAuth: padron:cargar)
  └── PadronImportPage
        ├── CohorteSelect  → useCohortes() (existente en admin/hooks)
        ├── MateriaSelect  → useMaterias() (existente en admin/hooks)
        ├── FileUploadZone → (reusar componente de features/comision/components/FileUploadZone)
        │
        ├── Paso 1 Preview: useCargarPadron() mutation
        │   └── padronService.cargarPadronPreview(file, cohorteId, materiaId)
        │       → POST /api/v1/padron/cargar?confirmar=false
        │       ← PadronCargaPreview { total_detectados, muestra[] }
        │
        ├── Paso 2 Confirmar: useCargarPadron() mutation (mismo hook, parámetro confirmar)
        │   └── padronService.confirmarCargaPadron(file, cohorteId, materiaId)
        │       → POST /api/v1/padron/cargar?confirmar=true
        │       ← VersionPadronRead { id, version, total_entradas, ... }
        │
        └── Sync Moodle: useSyncMoodle() mutation
            └── padronService.syncMoodle(cohorteId, materiaId)
                → POST /api/v1/padron/sync-moodle
                ← { mensaje: string }
```

---

## Implementation details

### 1. `frontend/src/features/padron/types/index.ts`

```typescript
import { z } from "zod";

export const entradaPadronSchema = z.object({
  id: z.string(),
  nombre: z.string(),
  email: z.string(),
  legajo: z.string().nullable(),
});

export const padronCargaPreviewSchema = z.object({
  total_detectados: z.number().int(),
  muestra: z.array(entradaPadronSchema),
  advertencias: z.array(z.string()).optional(),
});

export const versionPadronReadSchema = z.object({
  id: z.string(),
  version: z.number().int(),
  total_entradas: z.number().int(),
  created_at: z.string(),
});

export const padronSyncResponseSchema = z.object({
  mensaje: z.string(),
  sincronizados: z.number().int().optional(),
});

export type PadronCargaPreview = z.infer<typeof padronCargaPreviewSchema>;
export type VersionPadronRead = z.infer<typeof versionPadronReadSchema>;
export type PadronSyncResponse = z.infer<typeof padronSyncResponseSchema>;
```

**Nota**: los schemas exactos deben verificarse contra `backend/app/schemas/padron.py` antes de implementar. Los campos mostrados son los previsibles desde `backend/app/api/v1/routers/padron.py`.

### 2. `frontend/src/features/padron/services/padronService.ts`

```typescript
import { apiClient } from "@/shared/services/api";
import {
  padronCargaPreviewSchema,
  versionPadronReadSchema,
  padronSyncResponseSchema,
  type PadronCargaPreview,
  type VersionPadronRead,
  type PadronSyncResponse,
} from "../types";

export async function cargarPadronPreview(
  file: File,
  cohorteId: string,
  materiaId: string
): Promise<PadronCargaPreview> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<unknown>(
    `/api/v1/padron/cargar?materia_id=${materiaId}&cohorte_id=${cohorteId}&confirmar=false`,
    form
  );
  return padronCargaPreviewSchema.parse(data);
}

export async function confirmarCargaPadron(
  file: File,
  cohorteId: string,
  materiaId: string
): Promise<VersionPadronRead> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<unknown>(
    `/api/v1/padron/cargar?materia_id=${materiaId}&cohorte_id=${cohorteId}&confirmar=true`,
    form
  );
  return versionPadronReadSchema.parse(data);
}

export async function syncMoodle(
  cohorteId: string,
  materiaId: string
): Promise<PadronSyncResponse> {
  const { data } = await apiClient.post<unknown>(
    `/api/v1/padron/sync-moodle`,
    { materia_id: materiaId, cohorte_id: cohorteId }
  );
  return padronSyncResponseSchema.parse(data);
}
```

### 3. `frontend/src/features/padron/hooks/usePadron.ts`

```typescript
import { useMutation } from "@tanstack/react-query";
import { cargarPadronPreview, confirmarCargaPadron, syncMoodle } from "../services/padronService";
import type { PadronCargaPreview, VersionPadronRead, PadronSyncResponse } from "../types";

interface CargarPadronVars { file: File; cohorteId: string; materiaId: string; }

export function usePadronPreview() {
  return useMutation<PadronCargaPreview, Error, CargarPadronVars>({
    mutationFn: ({ file, cohorteId, materiaId }) =>
      cargarPadronPreview(file, cohorteId, materiaId),
  });
}

export function useConfirmarPadron() {
  return useMutation<VersionPadronRead, Error, CargarPadronVars>({
    mutationFn: ({ file, cohorteId, materiaId }) =>
      confirmarCargaPadron(file, cohorteId, materiaId),
  });
}

interface SyncMoodleVars { cohorteId: string; materiaId: string; }

export function useSyncMoodle() {
  return useMutation<PadronSyncResponse, Error, SyncMoodleVars>({
    mutationFn: ({ cohorteId, materiaId }) => syncMoodle(cohorteId, materiaId),
  });
}
```

### 4. `frontend/src/features/padron/pages/PadronImportPage.tsx`

Estructura del componente (< 200 LOC, regla de proyecto):

```tsx
export function PadronImportPage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [cohorteId, setCohorteId] = useState("");
  const [materiaId, setMateriaId] = useState("");
  const [preview, setPreview] = useState<PadronCargaPreview | null>(null);

  const previewMutation = usePadronPreview();
  const confirmarMutation = useConfirmarPadron();
  const syncMutation = useSyncMoodle();

  // hooks para los selects
  const { data: cohortes } = useCohortes(); // desde @/features/admin/hooks/useAdmin
  const { data: materias } = useMaterias(); // desde @/features/admin/hooks/useAdmin

  // Paso 1: subir y previsualizar
  async function handlePreview() { ... }

  // Paso 2: confirmar carga
  async function handleConfirmar() { ... }

  // Sync independiente
  async function handleSync() { ... }

  return (
    <div className="max-w-2xl">
      <h1>Importar Padrón de Alumnos</h1>
      {/* Select de cohorte */}
      {/* Select de materia */}
      {/* FileUploadZone (reusar de @/features/comision/components) */}
      {/* Botón "Previsualizar" */}
      {/* Preview: N alumnos detectados */}
      {/* Botón "Confirmar carga" */}
      {/* Separador */}
      {/* Botón "Sincronizar con Moodle" (independiente del CSV) */}
    </div>
  );
}
```

**Reutilización de `FileUploadZone`**: el componente `features/comision/components/FileUploadZone.tsx` puede importarse directamente. Si el módulo `padron` no debe tener dependencias cross-feature, se puede copiar/adaptar. Decisión: importar directamente — FileUploadZone es un componente genérico de UI, no lógica de dominio.

### 5. `frontend/src/app/router.tsx`

Agregar lazy import y ruta:

```tsx
const PadronImportPage = lazy(() =>
  import("@/features/padron/pages/PadronImportPage").then((m) => ({
    default: m.PadronImportPage,
  }))
);
```

Dentro de `children` del shell autenticado:
```tsx
{
  path: "/padron/importar",
  element: (
    <RequireAuth permission="padron:cargar">
      <Suspense fallback={<PageFallback />}>
        <PadronImportPage />
      </Suspense>
    </RequireAuth>
  ),
},
```

### 6. Menú — `frontend/src/app/menuConfig.ts` (o equivalente)

Agregar entrada con visibilidad condicionada al permiso `padron:cargar`. El patrón exacto depende de cómo esté implementado el menú — leer el archivo de configuración antes de editar.

---

## Verification

```bash
# TypeScript sin errores
cd frontend && npx tsc --noEmit

# Test manual E2E:
# 1. Login como COORDINADOR
# 2. Ver entrada "Padrón" en el menú
# 3. Navegar a /padron/importar
# 4. Seleccionar cohorte + materia + CSV → "Previsualizar" → N alumnos aparecen
# 5. "Confirmar carga" → feedback de versión creada
# 6. "Sincronizar con Moodle" → feedback de sync

# Login como PROFESOR (sin padron:cargar) → /padron/importar → redirige a /forbidden
```
