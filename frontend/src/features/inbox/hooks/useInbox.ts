import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getHilos,
  postHilo,
  postMensaje,
  patchMarcarLeido,
  getDestinatarios,
  type HiloCreatePayload,
} from "../services/inboxService";

const KEY = ["inbox"] as const;

export function useHilosQuery() {
  return useQuery({ queryKey: KEY, queryFn: getHilos });
}

export function useCreateHilo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: HiloCreatePayload) => postHilo(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

export function useReplyMensaje() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ hiloId, cuerpo }: { hiloId: string; cuerpo: string }) =>
      postMensaje(hiloId, cuerpo),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

export function useMarcarLeido() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ hiloId, mensajeId }: { hiloId: string; mensajeId: string }) =>
      patchMarcarLeido(hiloId, mensajeId),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

export function useDestinatarios(search: string, enabled: boolean) {
  return useQuery({
    queryKey: ["inbox", "destinatarios", search],
    queryFn: () => getDestinatarios(search),
    enabled: enabled && search.length >= 2,
  });
}
