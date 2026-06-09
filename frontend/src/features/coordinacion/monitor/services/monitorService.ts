import { apiClient } from "@/shared/services/api";
import type { MonitorFiltros } from "../types";

// Reusa el mismo endpoint de atrasados que usa el PROFESOR
const BASE = "/api/v1/analisis/atrasados";

export interface AlumnoMonitor {
  alumno_id: string;
  nombre: string;
  email: string;
  cohorte_id: string | null;
  entregas_faltantes: number;
  calificacion_promedio: number | null;
}

export async function getMonitor(filtros: MonitorFiltros = {}): Promise<AlumnoMonitor[]> {
  const params: Record<string, string> = {};
  if (filtros.materia_id) params["materia_id"] = filtros.materia_id;
  if (filtros.cohorte_id) params["cohorte_id"] = filtros.cohorte_id;
  if (filtros.fecha_desde) params["fecha_desde"] = filtros.fecha_desde;
  if (filtros.fecha_hasta) params["fecha_hasta"] = filtros.fecha_hasta;

  const { data } = await apiClient.get<AlumnoMonitor[]>(BASE, { params });
  return data;
}
