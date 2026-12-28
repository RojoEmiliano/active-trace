/**
 * features/comision/services/calificacionesService.ts
 *
 * Handles file upload to POST /api/v1/calificaciones/importar.
 * Uses multipart/form-data — axios sets Content-Type with boundary automatically
 * when passed a FormData instance.
 *
 * Both preview (confirmar=false) and confirm (confirmar=true) require the file
 * because the backend parses it on every request (no server-side session storage).
 */
import { apiClient } from "@/shared/services/api";
import {
  importarResponseSchema,
  calificacionCargarResponseSchema,
  type ImportarResponse,
  type CalificacionCargarResponse,
} from "../types";

// The shared client defaults to JSON, which would turn the FormData into "{}".
const MULTIPART = { headers: { "Content-Type": "multipart/form-data" } };

export async function importarCalificaciones(
  materiaId: string,
  asignacionId: string,
  file: File
): Promise<ImportarResponse> {
  const params = new URLSearchParams({
    materia_id: materiaId,
    asignacion_id: asignacionId,
    confirmar: "false",
  });

  const form = new FormData();
  form.append("file", file);

  const { data } = await apiClient.post<unknown>(
    `/api/v1/calificaciones/importar?${params.toString()}`,
    form,
    MULTIPART
  );

  return importarResponseSchema.parse(data);
}

export interface ConfirmarImportacionParams {
  materiaId: string;
  asignacionId: string;
  actividades: string[];
  file: File;
}

export async function confirmarImportacion(
  params: ConfirmarImportacionParams
): Promise<CalificacionCargarResponse> {
  // actividades[] must be serialized as repeated query params, not as JSON body
  const searchParams = new URLSearchParams({
    materia_id: params.materiaId,
    asignacion_id: params.asignacionId,
    confirmar: "true",
  });
  params.actividades.forEach((a) => searchParams.append("actividades", a));

  const form = new FormData();
  form.append("file", params.file);

  const { data } = await apiClient.post<unknown>(
    `/api/v1/calificaciones/importar?${searchParams.toString()}`,
    form,
    MULTIPART
  );

  return calificacionCargarResponseSchema.parse(data);
}
