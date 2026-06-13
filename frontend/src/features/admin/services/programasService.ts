import { apiClient } from "@/shared/services/api";

export interface ProgramaData {
  id: string;
  tenant_id: string;
  materia_id: string;
  carrera_id: string;
  cohorte_id: string;
  titulo: string;
  referencia_archivo: string;
  cargado_por: string;
  cargado_at: string;
  created_at: string;
  updated_at: string;
}

export interface ProgramaCreatePayload {
  materia_id: string;
  carrera_id: string;
  cohorte_id: string;
  titulo: string;
  referencia_archivo: string;
}

export async function getPrograma(
  materia_id: string,
  carrera_id: string,
  cohorte_id: string
): Promise<ProgramaData> {
  const { data } = await apiClient.get<ProgramaData>("/api/v1/programas", {
    params: { materia_id, carrera_id, cohorte_id },
  });
  return data;
}

export async function postPrograma(payload: ProgramaCreatePayload): Promise<ProgramaData> {
  const { data } = await apiClient.post<ProgramaData>("/api/v1/programas", payload);
  return data;
}

export async function deletePrograma(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/programas/${id}`);
}
