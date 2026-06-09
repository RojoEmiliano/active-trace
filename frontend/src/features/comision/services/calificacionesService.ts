/**
 * features/comision/services/calificacionesService.ts
 *
 * Handles file upload to POST /api/v1/calificaciones/importar.
 * Uses multipart/form-data — axios sets Content-Type with boundary automatically
 * when passed a FormData instance.
 */
import { apiClient } from "@/shared/services/api";
import { importarResponseSchema, type ImportarResponse } from "../types";

export async function importarCalificaciones(
  materiaId: string,
  file: File
): Promise<ImportarResponse> {
  const form = new FormData();
  form.append("materia_id", materiaId);
  form.append("file", file);

  const { data } = await apiClient.post<unknown>(
    "/api/v1/calificaciones/importar",
    form
  );

  return importarResponseSchema.parse(data);
}
