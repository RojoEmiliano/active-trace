/**
 * features/comision/hooks/useMetricasDocente.ts
 *
 * TanStack Query hook for fetching docente metrics.
 */
import { useQuery } from "@tanstack/react-query";
import { fetchMetricasDocente } from "../services/metricasService";

export function useMetricasDocente(materiaId: string) {
  return useQuery({
    queryKey: ["metricas-docente", materiaId],
    queryFn: () => fetchMetricasDocente(materiaId),
    enabled: !!materiaId,
  });
}
