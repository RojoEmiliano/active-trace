# Design: frontend-ranking-y-notas-finales

**Phase**: design | **Governance**: BAJO | **Status**: designed

---

## Architecture approach

El change sigue el patrón feature-based del frontend existente: service (Axios) → hook (TanStack Query) → page (React component). No se introduce ninguna nueva abstracción.

El módulo `features/comision/` ya tiene servicios (`atrasadosService.ts`, `calificacionesService.ts`) y hooks (`useAtrasados.ts`) de los que se puede copiar el patrón exacto. Los tipos van en `features/comision/types/index.ts` (agregar interfaces, no reemplazar las existentes).

La descarga CSV se implementa con el patrón browser-native (`URL.createObjectURL`), ya que el backend devuelve `StreamingResponse` con `Content-Disposition: attachment`. No hay dependencia de librerías externas.

---

## Component / data-flow map

```
RankingPage
  → useRanking(cohorteId, materiaId)
      → analisisService.getRanking({ cohorteId, materiaId })
          → GET /api/v1/analisis/ranking?materia_id=...&cohorte_id=...
          → [{ entrada_padron_id, nombre, apellidos, actividades_aprobadas, nota_promedio, posicion }]
  → <table> con columnas: Posición | Apellido y Nombre | Actividades Aprobadas | Promedio

NotasFinalesPage
  → useNotasFinales(cohorteId, materiaId)
      → analisisService.getNotasFinales({ cohorteId, materiaId })
          → GET /api/v1/analisis/notas-finales?materia_id=...&cohorte_id=...
          → [{ entrada_padron_id, nombre, apellidos, actividades, nota_promedio, aprobado_final }]
  → <table> con columnas: Apellido y Nombre | Actividades | Promedio | Estado Final
  → <button onClick={handleExportCSV}>
      → analisisService.getNotasFinalesCSV({ cohorteId, materiaId })
          → GET /api/v1/analisis/notas-finales?materia_id=...&cohorte_id=...&formato=csv
          → Blob (text/csv)
      → URL.createObjectURL(blob) → <a download="notas_finales.csv">.click()
```

---

## Implementation details

### `frontend/src/features/comision/services/analisisService.ts`

```typescript
import { apiClient } from "@/shared/services/api";
import type { RankingItem, NotaFinal } from "../types";

const BASE = "/api/v1/analisis";

export async function getRanking(params: {
  cohorteId: string;
  materiaId: string;
}): Promise<RankingItem[]> {
  const { data } = await apiClient.get<RankingItem[]>(`${BASE}/ranking`, {
    params: { cohorte_id: params.cohorteId, materia_id: params.materiaId },
  });
  return data;
}

export async function getNotasFinales(params: {
  cohorteId: string;
  materiaId: string;
}): Promise<NotaFinal[]> {
  const { data } = await apiClient.get<NotaFinal[]>(`${BASE}/notas-finales`, {
    params: { cohorte_id: params.cohorteId, materia_id: params.materiaId },
  });
  return data;
}

export async function getNotasFinalesCSV(params: {
  cohorteId: string;
  materiaId: string;
}): Promise<Blob> {
  const { data } = await apiClient.get<Blob>(`${BASE}/notas-finales`, {
    params: { cohorte_id: params.cohorteId, materia_id: params.materiaId, formato: "csv" },
    responseType: "blob",
  });
  return data;
}
```

### `frontend/src/features/comision/types/index.ts` (adiciones)

```typescript
export interface RankingItem {
  entrada_padron_id: string;
  nombre: string;
  apellidos: string;
  actividades_aprobadas: number;
  nota_promedio: number | null;
  posicion: number;
}

export interface NotaFinal {
  entrada_padron_id: string;
  nombre: string;
  apellidos: string;
  actividades: string[];
  nota_promedio: number | null;
  aprobado_final: boolean;
}
```

### `frontend/src/features/comision/hooks/useAnalisis.ts`

```typescript
import { useQuery } from "@tanstack/react-query";
import { getRanking, getNotasFinales } from "../services/analisisService";

export function useRanking(cohorteId: string, materiaId: string) {
  return useQuery({
    queryKey: ["ranking", cohorteId, materiaId],
    queryFn: () => getRanking({ cohorteId, materiaId }),
    enabled: Boolean(cohorteId && materiaId),
  });
}

export function useNotasFinales(cohorteId: string, materiaId: string) {
  return useQuery({
    queryKey: ["notas-finales", cohorteId, materiaId],
    queryFn: () => getNotasFinales({ cohorteId, materiaId }),
    enabled: Boolean(cohorteId && materiaId),
  });
}
```

### `frontend/src/features/comision/pages/NotasFinalesPage.tsx` — descarga CSV

```typescript
async function handleExportCSV() {
  const blob = await getNotasFinalesCSV({ cohorteId, materiaId });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `notas_finales_${materiaId}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
```

### Rutas en `frontend/src/app/router.tsx`

Agregar dentro del grupo de rutas de comisión:
```tsx
{ path: "/comision/:cohorteId/:materiaId/ranking", element: <RankingPage /> },
{ path: "/comision/:cohorteId/:materiaId/notas-finales", element: <NotasFinalesPage /> },
```

### Entradas en `frontend/src/app/menuConfig.ts`

```typescript
{
  label: "Ranking",
  icon: "🏆",
  path: "/comision",  // navega al selector de materia/cohorte
  requiredPermission: "atrasados:ver",
},
{
  label: "Notas Finales",
  icon: "📋",
  path: "/comision",
  requiredPermission: "atrasados:ver",
},
```

Nota: si el router de comisión tiene un layout con tabs de navegación interna, las entradas pueden ir ahí en lugar del menú global.

---

## Verification

```bash
# 1. TypeScript sin errores
cd frontend && npx tsc --noEmit

# 2. Tests unitarios frontend (si existen)
npm run test

# 3. Manual: con usuario COORDINADOR, navegar a /comision/<id>/<materia_id>/ranking
#    → tabla con alumnos ordenados por actividades aprobadas

# 4. Manual: botón "Exportar CSV" en NotasFinalesPage
#    → descarga archivo con Content-Type text/csv

# 5. Manual: usuario sin permiso atrasados:ver no ve entradas de menú
```
