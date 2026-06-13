import { apiClient } from "@/shared/services/api";

export interface GuardiaData {
  id: string;
  tenant_id: string;
  asignacion_id: string;
  materia_id: string;
  carrera_id: string | null;
  cohorte_id: string | null;
  fecha_hora: string;
  duracion_minutos: number;
  notas: string | null;
  created_at: string;
  updated_at: string;
}

export interface GuardiaCreatePayload {
  materia_id: string;
  carrera_id?: string | null;
  cohorte_id?: string | null;
  fecha_hora: string;
  duracion_minutos: number;
  notas?: string | null;
}

export interface GuardiaFiltros {
  materia_id?: string;
  cohorte_id?: string;
}

export async function getGuardias(params?: GuardiaFiltros): Promise<GuardiaData[]> {
  const { data } = await apiClient.get<GuardiaData[]>("/api/v1/guardias/", { params });
  return data;
}

export async function postGuardia(payload: GuardiaCreatePayload): Promise<GuardiaData> {
  const { data } = await apiClient.post<GuardiaData>("/api/v1/guardias/", payload);
  return data;
}
