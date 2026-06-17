import { useQuery } from "@tanstack/react-query";
import { getMonitor } from "../services/monitorService";
import type { MonitorFiltros } from "../types";

export function useMonitorCoordinacion(filtros: MonitorFiltros = {}) {
  return useQuery({
    queryKey: ["monitor-coordinacion", filtros],
    queryFn: () => getMonitor(filtros),
    enabled: !!filtros.materia_id && !!filtros.cohorte_id,
  });
}
