/**
 * features/comision/hooks/useAsignacionVigente.ts
 *
 * The signed-in teacher's current assignment for a materia. The commission routes only
 * carry the materia id, while the API also needs the assignment and the cohort.
 */
import { useMemo } from "react";
import { useMisAsignaciones } from "@/features/coordinacion/equipos/hooks/useEquipos";

export function useAsignacionVigente(materiaId: string) {
  const { data } = useMisAsignaciones();
  return useMemo(
    () =>
      data?.find((a) => a.materia_id === materiaId && a.estado_vigencia === "vigente") ?? null,
    [data, materiaId]
  );
}
