/**
 * features/comision/hooks/useConfirmarImportacion.ts
 *
 * TanStack Query mutation for confirming calificaciones import (step 2).
 * Sends the file again with the selected actividades as repeated query params.
 */
import { useMutation } from "@tanstack/react-query";
import {
  confirmarImportacion,
  type ConfirmarImportacionParams,
} from "../services/calificacionesService";
import type { CalificacionCargarResponse } from "../types";

export function useConfirmarImportacion() {
  return useMutation<
    CalificacionCargarResponse,
    Error,
    ConfirmarImportacionParams
  >({
    mutationFn: (vars) => confirmarImportacion(vars),
  });
}
