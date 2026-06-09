import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getTareas,
  postTarea,
  patchEstado,
  getComentarios,
  postComentario,
} from "../services/tareasService";
import type { EstadoTarea, TareaCreateRequest } from "../types";

export function useTareas() {
  return useQuery({
    queryKey: ["tareas"],
    queryFn: getTareas,
  });
}

export function useCreateTarea() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: TareaCreateRequest) => postTarea(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tareas"] }),
  });
}

export function useUpdateEstadoTarea() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, estado }: { id: string; estado: EstadoTarea }) => patchEstado(id, estado),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tareas"] }),
  });
}

export function useComentarios(tareaId: string) {
  return useQuery({
    queryKey: ["tareas", tareaId, "comentarios"],
    queryFn: () => getComentarios(tareaId),
    enabled: !!tareaId,
  });
}

export function useAddComentario(tareaId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (texto: string) => postComentario(tareaId, texto),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tareas", tareaId, "comentarios"] }),
  });
}
