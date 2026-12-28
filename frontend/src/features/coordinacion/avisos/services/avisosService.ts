import { apiClient } from "@/shared/services/api";
import type { AvisoResponse, AckResponse, AvisoContadores } from "../types";

const BASE = "/api/v1/avisos";

export interface AvisoCreatePayload {
  titulo: string;
  cuerpo: string;
  alcance: string;
  severidad: string;
  materia_id?: string;
  cohorte_id?: string;
  rol_destino?: string;
  requiere_ack: boolean;
  orden: number;
  inicio_en: string;
  fin_en?: string;
}

export async function getAvisos(): Promise<AvisoResponse[]> {
  const { data } = await apiClient.get<AvisoResponse[]>(`${BASE}/gestion`);
  return data;
}

export async function postAviso(payload: AvisoCreatePayload): Promise<AvisoResponse> {
  const { data } = await apiClient.post<AvisoResponse>(`${BASE}/`, payload);
  return data;
}

export async function putAviso(id: string, payload: Partial<AvisoCreatePayload>): Promise<AvisoResponse> {
  const { data } = await apiClient.put<AvisoResponse>(`${BASE}/${id}`, payload);
  return data;
}

export async function deleteAviso(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/${id}`);
}

export async function postAck(id: string): Promise<AckResponse> {
  const { data } = await apiClient.post<AckResponse>(`${BASE}/${id}/ack`);
  return data;
}

export async function getAcks(id: string): Promise<AvisoContadores> {
  const { data } = await apiClient.get<AvisoContadores>(`${BASE}/${id}/acks`);
  return data;
}
