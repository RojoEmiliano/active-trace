import { apiClient } from "@/shared/services/api";
import { sinVacios } from "@/shared/utils/payload";
import type {
  TareaResponse,
  TareaListResponse,
  ComentarioResponse,
  ComentarioListResponse,
  EstadoTarea,
  TareaCreateRequest,
} from "../types";

const BASE = "/api/tareas";

export async function getTareas(): Promise<TareaListResponse> {
  const { data } = await apiClient.get<TareaListResponse>(`${BASE}/`);
  return data;
}

export async function postTarea(payload: TareaCreateRequest): Promise<TareaResponse> {
  const { data } = await apiClient.post<TareaResponse>(`${BASE}/`, sinVacios(payload));
  return data;
}

export async function patchEstado(id: string, estado: EstadoTarea): Promise<TareaResponse> {
  const { data } = await apiClient.patch<TareaResponse>(`${BASE}/${id}/estado`, { estado });
  return data;
}

export async function getComentarios(id: string): Promise<ComentarioListResponse> {
  const { data } = await apiClient.get<ComentarioListResponse>(`${BASE}/${id}/comentarios`);
  return data;
}

export async function postComentario(id: string, texto: string): Promise<ComentarioResponse> {
  const { data } = await apiClient.post<ComentarioResponse>(`${BASE}/${id}/comentarios`, { texto });
  return data;
}
