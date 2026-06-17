/**
 * features/coloquios/hooks/useColoquiosAlumno.ts
 *
 * TanStack Query hooks for the alumno coloquios module.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  cancelarReserva,
  getMisReservas,
  reservarTurno,
} from "../services/coloquioAlumnoService";
import { getConvocatorias } from "../../coordinacion/coloquios/services/coloquiosService";

const MIS_RESERVAS_KEY = ["mis-reservas-coloquio"] as const;
const CONVOCATORIAS_ALUMNO_KEY = ["coloquios", "convocatorias-alumno"] as const;

export function useConvocatoriasAlumno() {
  return useQuery({
    queryKey: CONVOCATORIAS_ALUMNO_KEY,
    queryFn: getConvocatorias,
  });
}

export function useMisReservas() {
  return useQuery({
    queryKey: MIS_RESERVAS_KEY,
    queryFn: getMisReservas,
  });
}

export function useReservarTurno() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      evaluacionId,
      fechaHora,
    }: {
      evaluacionId: string;
      fechaHora: string;
    }) => reservarTurno(evaluacionId, fechaHora),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: MIS_RESERVAS_KEY }),
  });
}

export function useCancelarReserva() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (reservaId: string) => cancelarReserva(reservaId),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: MIS_RESERVAS_KEY }),
  });
}
