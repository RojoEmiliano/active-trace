import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getMetricas,
  getConvocatorias,
  postConvocatoria,
  patchConvocatoria,
  deleteConvocatoria,
  postImportarAlumnos,
  type ConvocatoriaCreatePayload,
} from "../services/coloquiosService";

export function useMetricasColoquios() {
  return useQuery({
    queryKey: ["coloquios", "metricas"],
    queryFn: getMetricas,
  });
}

export function useConvocatorias() {
  return useQuery({
    queryKey: ["coloquios", "convocatorias"],
    queryFn: getConvocatorias,
  });
}

export function useCreateConvocatoria() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ConvocatoriaCreatePayload) => postConvocatoria(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["coloquios"] }),
  });
}

export function useUpdateConvocatoria() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<ConvocatoriaCreatePayload> }) =>
      patchConvocatoria(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["coloquios"] }),
  });
}

export function useDeleteConvocatoria() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteConvocatoria(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["coloquios"] }),
  });
}

export function useImportarAlumnos() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ convocatoriaId, alumnoIds }: { convocatoriaId: string; alumnoIds: string[] }) =>
      postImportarAlumnos(convocatoriaId, alumnoIds),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["coloquios"] }),
  });
}
