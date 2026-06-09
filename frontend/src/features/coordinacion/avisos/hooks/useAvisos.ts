import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getAvisos,
  postAviso,
  putAviso,
  deleteAviso,
  getAcks,
  type AvisoCreatePayload,
} from "../services/avisosService";

export function useAvisos() {
  return useQuery({
    queryKey: ["avisos"],
    queryFn: getAvisos,
  });
}

export function useCreateAviso() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: AvisoCreatePayload) => postAviso(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["avisos"] }),
  });
}

export function useUpdateAviso() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<AvisoCreatePayload> }) =>
      putAviso(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["avisos"] }),
  });
}

export function useDeleteAviso() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteAviso(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["avisos"] }),
  });
}

export function useAcks(id: string) {
  return useQuery({
    queryKey: ["avisos", id, "acks"],
    queryFn: () => getAcks(id),
    enabled: !!id,
  });
}
