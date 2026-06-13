import { apiClient } from "@/shared/services/api";

export type TipoFecha = "Parcial" | "TP" | "Coloquio" | "Recuperatorio";

export interface FechaAcademicaData {
  id: string;
  tenant_id: string;
  materia_id: string;
  cohorte_id: string;
  tipo: TipoFecha;
  numero: number;
  fecha: string;
  titulo: string;
  descripcion: string | null;
  periodo: string | null;
  created_at: string;
  updated_at: string;
}

export interface FechaCreatePayload {
  materia_id: string;
  cohorte_id: string;
  tipo: TipoFecha;
  numero: number;
  fecha: string;
  titulo: string;
  descripcion?: string | null;
  periodo?: string | null;
}

export interface FechaUpdatePayload {
  fecha?: string | null;
  titulo?: string | null;
  descripcion?: string | null;
  periodo?: string | null;
}

export interface FechaFiltros {
  materia_id?: string;
  cohorte_id?: string;
  tipo?: TipoFecha;
  periodo?: string;
}

export async function getFechas(params?: FechaFiltros): Promise<FechaAcademicaData[]> {
  const { data } = await apiClient.get<FechaAcademicaData[]>("/api/v1/fechas-academicas", {
    params,
  });
  return data;
}

export async function postFecha(payload: FechaCreatePayload): Promise<FechaAcademicaData> {
  const { data } = await apiClient.post<FechaAcademicaData>("/api/v1/fechas-academicas", payload);
  return data;
}

export async function patchFecha(id: string, payload: FechaUpdatePayload): Promise<FechaAcademicaData> {
  const { data } = await apiClient.patch<FechaAcademicaData>(`/api/v1/fechas-academicas/${id}`, payload);
  return data;
}

export async function deleteFecha(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/fechas-academicas/${id}`);
}
