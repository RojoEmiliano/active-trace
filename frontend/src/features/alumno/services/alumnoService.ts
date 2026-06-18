import { apiClient } from "@/shared/services/api";

export interface CalificacionAlumnoItem {
  actividad: string;
  nota_numerica: number | null;
  nota_textual: string | null;
  aprobado: boolean;
}

export interface MateriaAlumnoItem {
  materia_id: string;
  materia_nombre: string;
  materia_codigo: string;
  cohorte_id: string;
  cohorte_nombre: string;
  cohorte_anio: number;
  calificaciones: CalificacionAlumnoItem[];
  total: number;
  aprobadas: number;
  umbral_pct: number | null;
  estado_atraso: "al_dia" | "atrasado" | "sin_datos";
}

export interface SituacionAlumno {
  nombre: string | null;
  apellidos: string | null;
  materias: MateriaAlumnoItem[];
}

export async function getMiSituacion(): Promise<SituacionAlumno> {
  const { data } = await apiClient.get<SituacionAlumno>("/api/v1/alumnos/me/situacion");
  return data;
}
