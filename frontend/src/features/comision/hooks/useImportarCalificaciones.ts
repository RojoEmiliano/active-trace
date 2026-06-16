/**
 * features/comision/hooks/useImportarCalificaciones.ts
 *
 * TanStack Query mutation for uploading calificaciones file (preview step).
 */
import { useMutation } from "@tanstack/react-query";
import { importarCalificaciones } from "../services/calificacionesService";
import type { ImportarResponse } from "../types";

interface ImportarVariables {
  materiaId: string;
  asignacionId: string;
  file: File;
}

export function useImportarCalificaciones() {
  return useMutation<ImportarResponse, Error, ImportarVariables>({
    mutationFn: ({ materiaId, asignacionId, file }) =>
      importarCalificaciones(materiaId, asignacionId, file),
  });
}
