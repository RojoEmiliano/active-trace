# Proposal — c-22-frontend-academico-docente

## Qué

Feature de gestión de comisión para roles PROFESOR y TUTOR. Implementa cinco pantallas
React dentro del módulo `features/comision/` que cubren el flujo central del PROFESOR
(FL-02) y el flujo de comunicación masiva (FL-04):

1. **ImportarCalificaciones** — upload de archivo xlsx/csv, preview de actividades detectadas, selección de columnas a importar.
2. **TablaAtrasados** — lista filtrable de alumnos con entregas faltantes/calificación bajo umbral.
3. **ComunicarAtrasados** — selección de destinatarios, preview del mensaje, envío y tracking de estado.
4. **MonitorSeguimiento** — dashboard con métricas de interacciones del docente y últimas calificaciones cargadas.
5. **ConfigUmbral** — formulario para configurar el umbral de aprobación de la materia.

## Por qué

El flujo de importar calificaciones → detectar atrasados → comunicar es el flujo de mayor
valor y uso del sistema para el rol PROFESOR (FL-02). Sin este módulo de frontend, los
docentes no tienen interfaz para operar su comisión. Corresponde a la Épica 1 (F1.1),
Épica 2 (F2.1, F2.2, F2.8) y Épica 3 (F3.1, F3.2) de la KB.

## Alcance

### Incluido
- Módulo `frontend/src/features/comision/` con estructura feature-based estándar
- Tipos TypeScript para todos los DTOs de API
- Services (hooks de TanStack Query + funciones axios) para los 8 endpoints
- Cinco componentes Page + componentes de UI internos al módulo
- Rutas lazy-loaded en `router.tsx` bajo `/comision/:materiaId/`
- Entradas de menú en `menuConfig.ts` (protegidas por permiso)
- Tests de componente con Vitest + @testing-library/react (happy path + guard checks)

### Excluido
- Backend endpoints (ya provistos)
- Lógica de parseo de xlsx en el frontend (delegada al backend via multipart POST)
- Flujo de aprobación del COORDINADOR (F3.3) — scope de otro change
- Módulo de mensajería interna (F3.4) — scope separado

## Permisos involucrados
- `calificaciones:importar` — ImportarCalificaciones, ConfigUmbral
- `analisis:ver` — TablaAtrasados, MonitorSeguimiento
- `comunicaciones:enviar` — ComunicarAtrasados

## Endpoints consumidos
```
POST   /api/v1/calificaciones/importar
GET    /api/v1/analisis/atrasados?materia_id=&cohorte_id=
GET    /api/v1/comunicaciones?materia_id=
POST   /api/v1/comunicaciones
GET    /api/v1/comunicaciones/{id}/estado
PATCH  /api/v1/umbral/{materia_id}
GET    /api/v1/umbral/{materia_id}
GET    /api/v1/metricas/docente?materia_id=
```

## Riesgos
- Los endpoint de backend son contratos de interfaz asumidos — si el schema real difiere,
  los tipos TypeScript deberán ajustarse.
- El upload multipart requiere que `apiClient` acepte `Content-Type: multipart/form-data`
  (el interceptor de request no debe sobreescribir ese header).
