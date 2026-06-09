# Design — c-22-frontend-academico-docente

## D-01 — Estructura del módulo

```
frontend/src/features/comision/
├── types/
│   └── index.ts                    # DTOs TypeScript + schemas Zod
├── services/
│   ├── calificacionesService.ts    # POST /api/v1/calificaciones/importar
│   ├── atrasadosService.ts         # GET /api/v1/analisis/atrasados
│   ├── comunicacionesService.ts    # GET/POST /api/v1/comunicaciones, GET estado
│   ├── umbralService.ts            # GET/PATCH /api/v1/umbral/:materiaId
│   └── metricasService.ts          # GET /api/v1/metricas/docente
├── hooks/
│   ├── useImportarCalificaciones.ts
│   ├── useAtrasados.ts
│   ├── useComunicaciones.ts
│   ├── useUmbral.ts
│   └── useMetricasDocente.ts
├── components/
│   ├── FileUploadZone.tsx          # drag-and-drop / file picker reutilizable
│   ├── ActividadSelector.tsx       # lista de actividades con checkboxes
│   ├── AlumnoTable.tsx             # tabla genérica con selección
│   ├── EstadoBadge.tsx             # badge Pendiente/Enviado/Fallido/Cancelado
│   └── MensajePreview.tsx          # preview read-only del mensaje
├── pages/
│   ├── ImportarCalificacionesPage.tsx
│   ├── TablaAtrasadosPage.tsx
│   ├── ComunicarAtrasadosPage.tsx
│   ├── MonitorSeguimientoPage.tsx
│   └── ConfigUmbralPage.tsx
└── __tests__/
    ├── ImportarCalificacionesPage.test.tsx
    ├── TablaAtrasadosPage.test.tsx
    ├── ComunicarAtrasadosPage.test.tsx
    ├── MonitorSeguimientoPage.test.tsx
    └── ConfigUmbralPage.test.tsx
```

## D-02 — Tipos TypeScript (contratos de API)

Todos los tipos se infieren de schemas Zod para garantizar validación en runtime.
`extra: 'strip'` es suficiente para respuestas (el backend puede agregar campos futuros
sin romper el cliente); `extra: 'forbid'` aplica solo a schemas de request.

### Entidades principales

```typescript
// Alumno atrasado
interface AlumnoAtrasado {
  alumno_id: string;
  nombre: string;
  email: string;
  cohorte_id: string | null;
  entregas_faltantes: number;
  calificacion_promedio: number | null;
}

// Comunicación
interface Comunicacion {
  id: string;
  materia_id: string;
  destinatario_email: string;
  destinatario_nombre: string;
  asunto: string;
  cuerpo: string;
  estado: "Pendiente" | "Enviando" | "Enviado" | "Fallido" | "Cancelado";
  created_at: string;
}

// Umbral
interface UmbralMateria {
  materia_id: string;
  porcentaje: number;       // 0–100
  ventana_dias: number | null;
}

// Métricas docente
interface MetricasDocente {
  total_importaciones: number;
  total_comunicaciones_enviadas: number;
  ultima_importacion: string | null;
  ultimas_calificaciones: {
    alumno_nombre: string;
    actividad: string;
    calificacion: number;
    fecha: string;
  }[];
}
```

## D-03 — Patrón de hooks (TanStack Query)

Todos los hooks de lectura usan `useQuery`; los de mutación usan `useMutation`.
El `queryKey` incluye `materiaId` para invalidación precisa.

```typescript
// Ejemplo — useAtrasados
export function useAtrasados(materiaId: string, cohorteId?: string) {
  return useQuery({
    queryKey: ["atrasados", materiaId, cohorteId],
    queryFn: () => fetchAtrasados(materiaId, cohorteId),
    enabled: !!materiaId,
  });
}
```

## D-04 — Upload de archivo (multipart)

El `apiClient` de axios preserva el `Content-Type` cuando se le pasa un `FormData`
(axios lo setea automáticamente con boundary correcto). El interceptor de request
no debe sobreescribir ese header — se verifica que no lo haga (ya implementado: solo
agrega `Authorization`, no toca `Content-Type`).

```typescript
async function importarCalificaciones(materiaId: string, file: File) {
  const form = new FormData();
  form.append("materia_id", materiaId);
  form.append("file", file);
  // axios autodetecta multipart cuando recibe FormData
  const { data } = await apiClient.post("/api/v1/calificaciones/importar", form);
  return data;
}
```

## D-05 — Rutas

Lazy-loaded bajo el shell autenticado. Cada ruta recibe el permiso necesario via
`<RequireAuth permission="...">`:

```
/comision/:materiaId/importar     → ImportarCalificacionesPage   (calificaciones:importar)
/comision/:materiaId/atrasados    → TablaAtrasadosPage            (analisis:ver)
/comision/:materiaId/comunicar    → ComunicarAtrasadosPage        (comunicaciones:enviar)
/comision/:materiaId/monitor      → MonitorSeguimientoPage        (analisis:ver)
/comision/:materiaId/umbral       → ConfigUmbralPage              (calificaciones:importar)
```

## D-06 — Menú

Se agrega una entrada de nivel superior "Comisiones" en `menuConfig.ts` con
`requiredPermission: "analisis:ver"`. Las sub-rutas por materia se navegan desde
dentro del módulo (no desde el menú lateral).

## D-07 — Tamaño de componentes

Todos los componentes deben tener < 200 LOC. Si un Page crece, extraer sub-componentes
al directorio `components/`.

## D-08 — Formularios

React Hook Form + Zod via `@hookform/resolvers/zod`. Cada formulario tiene su schema
Zod definido en `types/index.ts` (o inline si es trivial).

## D-09 — Estados de carga y error

Patrón uniforme en todas las pages:
- `isLoading` → skeleton o spinner centrado
- `isError` → mensaje de error con botón "Reintentar"
- `data` → contenido principal
