/**
 * features/comision/hooks/useMetricasDocente.ts
 *
 * TanStack Query hook for monitor seguimiento docente.
 */
import { useQuery } from "@tanstack/react-query";
import { fetchMonitorSeguimiento } from "../services/metricasService";

export function useMetricasDocente(materiaId: string, cohorteId?: string) {
  return useQuery({
    queryKey: ["monitor-seguimiento", materiaId, cohorteId],
    queryFn: () => fetchMonitorSeguimiento(materiaId, cohorteId),
    enabled: !!materiaId,
  });
}
