import { apiClient as api } from "@/shared/services/api";

export interface MensajeData {
  id: string;
  hilo_id: string;
  autor_id: string;
  autor_nombre: string | null;
  autor_apellidos: string | null;
  cuerpo: string;
  leido_at: string | null;
  created_at: string;
}

export interface HiloData {
  id: string;
  asunto: string;
  creado_por: string;
  cerrado: boolean;
  created_at: string;
  mensajes: MensajeData[];
  no_leidos: number;
}

export interface HiloCreatePayload {
  asunto: string;
  cuerpo: string;
  destinatarios: string[];
}

export async function getHilos(): Promise<HiloData[]> {
  const res = await api.get<HiloData[]>("/api/v1/inbox");
  return res.data;
}

export async function postHilo(payload: HiloCreatePayload): Promise<HiloData> {
  const res = await api.post<HiloData>("/api/v1/inbox", payload);
  return res.data;
}

export async function postMensaje(hiloId: string, cuerpo: string): Promise<MensajeData> {
  const res = await api.post<MensajeData>(`/api/v1/inbox/${hiloId}/mensajes`, { cuerpo });
  return res.data;
}

export async function patchMarcarLeido(hiloId: string, mensajeId: string): Promise<MensajeData> {
  const res = await api.patch<MensajeData>(`/api/v1/inbox/${hiloId}/mensajes/${mensajeId}/leer`);
  return res.data;
}

export interface DestinatarioData {
  id: string;
  nombre: string | null;
  apellidos: string | null;
  email: string;
}

export async function getDestinatarios(search: string): Promise<DestinatarioData[]> {
  const res = await api.get<DestinatarioData[]>("/api/v1/inbox/destinatarios", {
    params: { search },
  });
  return res.data;
}
