import { apiClient } from "@/shared/services/api";
import type {
  ConvocatoriaOut,
  MetricasColoquios,
  AlumnosImportResult,
} from "../types";

const BASE = "/api/v1/coloquios";

export async function getMetricas(): Promise<MetricasColoquios> {
  const { data } = await apiClient.get<MetricasColoquios>(`${BASE}/metricas`);
  return data;
}

export async function getConvocatorias(): Promise<ConvocatoriaOut[]> {
  const { data } = await apiClient.get<ConvocatoriaOut[]>(`${BASE}/convocatorias`);
  return data;
}

export interface ConvocatoriaCreatePayload {
  materia_id: string;
  cohorte_id: string;
  instancia: string;
  dias_disponibles: number;
  fecha_inicio: string;
  cupos_por_dia: number;
}

export async function postConvocatoria(payload: ConvocatoriaCreatePayload): Promise<ConvocatoriaOut> {
  const { data } = await apiClient.post<ConvocatoriaOut>(`${BASE}/convocatorias`, payload);
  return data;
}

export async function patchConvocatoria(
  id: string,
  payload: Partial<Omit<ConvocatoriaCreatePayload, "materia_id" | "cohorte_id">>
): Promise<ConvocatoriaOut> {
  const { data } = await apiClient.patch<ConvocatoriaOut>(`${BASE}/convocatorias/${id}`, payload);
  return data;
}

export async function deleteConvocatoria(id: string): Promise<void> {
  await apiClient.delete(`${BASE}/convocatorias/${id}`);
}

export async function postImportarAlumnos(
  convocatoriaId: string,
  alumnoIds: string[]
): Promise<AlumnosImportResult> {
  const { data } = await apiClient.post<AlumnosImportResult>(
    `${BASE}/convocatorias/${convocatoriaId}/alumnos`,
    { alumno_ids: alumnoIds }
  );
  return data;
}
