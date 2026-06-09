import { apiClient } from "@/shared/services/api";
import type { InstanciaEncuentroAdmin } from "../types";

export async function getEncuentrosAdmin(): Promise<InstanciaEncuentroAdmin[]> {
  const { data } = await apiClient.get<InstanciaEncuentroAdmin[]>("/api/v1/encuentros/admin");
  return data;
}
