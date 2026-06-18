import { useQuery } from "@tanstack/react-query";
import { getMiSituacion } from "../services/alumnoService";
import { getAvisos } from "@/features/coordinacion/avisos/services/avisosService";

export function useMiSituacion() {
  return useQuery({
    queryKey: ["alumno", "situacion"],
    queryFn: getMiSituacion,
  });
}

export function useMisAvisos() {
  return useQuery({
    queryKey: ["avisos", "feed"],
    queryFn: getAvisos,
  });
}
