/**
 * features/coloquios/types/index.ts — TypeScript types for the alumno coloquios module.
 *
 * Matches the backend ReservaOut schema (C-14).
 * ReservaEstado values: "Activa" | "Cancelada"
 */
export interface ReservaAlumno {
  id: string;
  tenant_id: string;
  evaluacion_id: string;
  alumno_id: string;
  fecha_hora: string;    // ISO 8601
  estado: "Activa" | "Cancelada";
  created_at: string;    // ISO 8601
}
