import { apiClient } from "@/shared/services/api";
import type { Carrera, CarreraForm } from "../types";

const BASE = "/api/v1/admin/carreras";

export async function getCarreras(): Promise<Carrera[]> {
  const { data } = await apiClient.get<Carrera[]>(BASE);
  return data;
}

export async function postCarrera(payload: Omit<CarreraForm, "estado">): Promise<Carrera> {
  const { data } = await apiClient.post<Carrera>(BASE, payload);
  return data;
}

export async function patchCarrera(id: string, payload: Partial<CarreraForm>): Promise<Carrera> {
  const { data } = await apiClient.patch<Carrera>(`${BASE}/${id}`, payload);
  return data;
}
