# Design: frontend-coloquios-alumno

**Phase**: design | **Governance**: BAJO | **Status**: designed

---

## Architecture approach

Módulo nuevo `features/coloquios/` independiente del módulo `features/coordinacion/coloquios/`. La separación es intencional: los dos módulos tienen roles distintos (ALUMNO vs COORDINADOR), permisos distintos (`coloquios:reservar` vs `coloquios:gestionar`) y endpoints distintos. Compartir el módulo de coordinación generaría acoplamiento innecesario.

El patrón sigue el estándar del frontend: `types/` → `services/` → `hooks/` → `pages/`. Las mutations de TanStack Query invalidan la cache de `mis-reservas-coloquio` en `onSuccess` para que la UI refleje inmediatamente el cambio.

Decisión clave sobre el endpoint de convocatorias: `GET /api/v1/coloquios/convocatorias` requiere `coloquios:gestionar`. El ALUMNO no tiene ese permiso, por lo tanto **la fuente de datos para el alumno es exclusivamente `GET /api/v1/coloquios/mis-reservas`**. Este endpoint devuelve las reservas activas del alumno, incluyendo `evaluacion_id`. La información de la convocatoria (instancia, fecha, materia) debe inferirse de los datos de la reserva o solicitarse a un endpoint accesible. En el MVP, la página del alumno muestra sus reservas activas y un formulario para reservar si conoce el `evaluacion_id` (por ejemplo, comunicado por la coordinación). Una segunda iteración puede agregar un endpoint `GET /api/v1/coloquios/disponibles` con `coloquios:reservar`.

---

## Component / data-flow map

```
ColoquiosAlumnoPage
  ├─ useMisReservas()
  │    → GET /api/v1/coloquios/mis-reservas       (requiere coloquios:reservar)
  │    → ReservaAlumno[]
  │
  ├─ "Mi Reserva Activa" (si reservas.some(r => r.estado === "Activa"))
  │    ├─ Card con evaluacion_id, fecha_hora, estado
  │    └─ Botón "Cancelar" → useCancelarReserva()
  │         → DELETE /api/v1/coloquios/reservas/{id}
  │         → onSuccess: invalidate ['mis-reservas-coloquio']
  │
  └─ "Reservar Turno" (si no tiene reserva activa)
       ├─ Input: evaluacion_id (UUID de la convocatoria)
       ├─ Input: fecha_hora (datetime-local)
       └─ Botón "Reservar" → useReservarTurno()
            → POST /api/v1/coloquios/convocatorias/{evaluacion_id}/reservas
            → onSuccess: invalidate ['mis-reservas-coloquio']
            → onError 409: mostrar "Ya tenés una reserva activa"
```

---

## Implementation details

### `frontend/src/features/coloquios/types/index.ts`

```typescript
export interface ReservaAlumno {
  id: string;
  evaluacion_id: string;
  fecha_hora: string;        // ISO 8601
  estado: "Activa" | "Cancelada" | "Confirmada";
  created_at: string;
}
```

Nota: `ConvocatoriaDisponible` se posterga para una iteración con endpoint dedicado. En el MVP el alumno ingresa el UUID manualmente o proviene de un aviso.

### `frontend/src/features/coloquios/services/coloquioAlumnoService.ts`

```typescript
import { apiClient } from "@/shared/services/api";
import type { ReservaAlumno } from "../types";

const BASE = "/api/v1/coloquios";

export async function getMisReservas(): Promise<ReservaAlumno[]> {
  const { data } = await apiClient.get<ReservaAlumno[]>(`${BASE}/mis-reservas`);
  return data;
}

export async function reservarTurno(
  evaluacionId: string,
  fechaHora: string
): Promise<ReservaAlumno> {
  const { data } = await apiClient.post<ReservaAlumno>(
    `${BASE}/convocatorias/${evaluacionId}/reservas`,
    { fecha_hora: fechaHora }
  );
  return data;
}

export async function cancelarReserva(reservaId: string): Promise<void> {
  await apiClient.delete(`${BASE}/reservas/${reservaId}`);
}
```

### `frontend/src/features/coloquios/hooks/useColoquiosAlumno.ts`

```typescript
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cancelarReserva, getMisReservas, reservarTurno } from "../services/coloquioAlumnoService";

const MIS_RESERVAS_KEY = ["mis-reservas-coloquio"] as const;

export function useMisReservas() {
  return useQuery({ queryKey: MIS_RESERVAS_KEY, queryFn: getMisReservas });
}

export function useReservarTurno() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ evaluacionId, fechaHora }: { evaluacionId: string; fechaHora: string }) =>
      reservarTurno(evaluacionId, fechaHora),
    onSuccess: () => qc.invalidateQueries({ queryKey: MIS_RESERVAS_KEY }),
  });
}

export function useCancelarReserva() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (reservaId: string) => cancelarReserva(reservaId),
    onSuccess: () => qc.invalidateQueries({ queryKey: MIS_RESERVAS_KEY }),
  });
}
```

### `frontend/src/features/coloquios/pages/ColoquiosAlumnoPage.tsx` — estructura

El componente tiene dos secciones condicionales:
1. Si `reservas.some(r => r.estado === "Activa")`: muestra la reserva activa con botón "Cancelar Reserva".
2. Si no hay reserva activa: muestra un formulario mínimo (dos inputs: UUID de convocatoria y fecha/hora) con botón "Reservar".

Verificar antes de implementar si `ReservaCreate` en el backend acepta `fecha_hora` como string ISO o si espera un formato diferente — leer `backend/app/schemas/coloquio.py`.

### `frontend/src/app/menuConfig.ts` — nueva entrada

```typescript
{
  label: "Mis Coloquios",
  icon: "📝",
  path: "/mis-coloquios",
  requiredPermission: "coloquios:reservar",
},
```

---

## Verification

```bash
# 1. TypeScript sin errores
cd frontend && npx tsc --noEmit

# 2. Manual con usuario ALUMNO:
#    a. Navegar a /mis-coloquios → página carga sin errores
#    b. Si no tiene reservas: ver formulario "Reservar Turno"
#    c. Ingresar evaluacion_id válido y fecha_hora → reserva creada
#    d. Página se actualiza mostrando la reserva activa
#    e. Click "Cancelar Reserva" → reserva cancelada, página se actualiza

# 3. Con usuario COORDINADOR (sin coloquios:reservar): entrada de menú no visible

# 4. Verificar que el body del POST no incluye alumno_id
#    → inspeccionar Network tab: request a /convocatorias/{id}/reservas
#       debe tener solo { fecha_hora: "..." }
```

Verificar permiso `coloquios:reservar` en el seed:
```sql
SELECT p.codigo, r.nombre
FROM permiso p
JOIN rol_permiso rp ON rp.permiso_id = p.id
JOIN rol r ON r.id = rp.rol_id
WHERE p.codigo = 'coloquios:reservar';
-- debe devolver al menos una fila con rol 'Alumno' o 'ALUMNO'
```
