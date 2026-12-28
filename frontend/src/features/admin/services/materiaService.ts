import { apiClient } from "@/shared/services/api";
import type { Materia, MateriaForm } from "../types";

const BASE = "/api/v1/admin/materias";

export async function getMaterias(): Promise<Materia[]> {
  const { data } = await apiClient.get<Materia[]>(BASE);
  return data;
}

export async function postMateria(payload: Omit<MateriaForm, "estado">): Promise<Materia> {
  const { data } = await apiClient.post<Materia>(BASE, payload);
  return data;
}

export async function patchMateria(id: string, payload: Partial<MateriaForm>): Promise<Materia> {
  const { data } = await apiClient.patch<Materia>(`${BASE}/${id}`, payload);
  return data;
}
