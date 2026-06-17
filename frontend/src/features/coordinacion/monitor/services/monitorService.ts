import { apiClient } from "@/shared/services/api";
import type { MonitorFiltros } from "../types";

const BASE = "/api/v1/analisis/atrasados";

export interface AlumnoMonitor {
  entrada_padron_id: string;
  nombre: string;
  apellidos: string;
  motivo: string;
  actividades_faltantes: string[];
  actividades_insuficientes: string[];
}

export async function getMonitor(filtros: MonitorFiltros): Promise<AlumnoMonitor[]> {
  const params: Record<string, string> = {
    materia_id: filtros.materia_id!,
    cohorte_id: filtros.cohorte_id!,
  };
  if (filtros.busqueda) params["busqueda"] = filtros.busqueda;

  const { data } = await apiClient.get<AlumnoMonitor[]>(BASE, { params });
  return data;
}
