/**
 * features/comision/hooks/useUmbral.ts
 *
 * TanStack Query hooks for umbral materia: get and patch.
 */
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchUmbral, patchUmbral } from "../services/umbralService";

export function useUmbral(materiaId: string) {
  return useQuery({
    queryKey: ["umbral", materiaId],
    queryFn: () => fetchUmbral(materiaId),
    enabled: !!materiaId,
  });
}

export function usePatchUmbral(materiaId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: {
      porcentaje: number;
      ventana_dias: number | null;
    }) => patchUmbral(materiaId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["umbral", materiaId] });
    },
  });
}
