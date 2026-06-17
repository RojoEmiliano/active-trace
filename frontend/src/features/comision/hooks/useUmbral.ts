/**
 * features/comision/hooks/useUmbral.ts
 *
 * TanStack Query hooks for umbral materia: get and save.
 * Acepta asignacionId (no materiaId) porque el backend filtra por asignacion.
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchUmbral, saveUmbral } from "../services/umbralService";
import type { UmbralMateria } from "../types";

export function useUmbral(asignacionId: string | null) {
  return useQuery({
    queryKey: ["umbral", asignacionId],
    queryFn: () => fetchUmbral(asignacionId!),
    enabled: !!asignacionId,
  });
}

export function useSaveUmbral(asignacionId: string | null) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      current,
      materiaId,
      payload,
    }: {
      current: UmbralMateria;
      materiaId: string;
      payload: { umbral_pct: number; valores_aprobatorios: string[] };
    }) => saveUmbral(current, materiaId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["umbral", asignacionId] });
    },
  });
}
