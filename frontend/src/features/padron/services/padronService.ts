/**
 * features/padron/services/padronService.ts — HTTP service for padron endpoints.
 *
 * Endpoints verified against backend/app/api/v1/routers/padron.py (C-09):
 * - POST /api/v1/padron/cargar?materia_id=&cohorte_id=&confirmar=false  → PadronCargaPreview
 * - POST /api/v1/padron/cargar?materia_id=&cohorte_id=&confirmar=true   → VersionPadronRead (201)
 * - POST /api/v1/padron/sync-moodle (body: PadronSyncMoodleInput)       → VersionPadronRead (201)
 *
 * DEVIATION from design.md:
 * - syncMoodle requires course_id, moodle_base_url, moodle_token fields (Moodle credentials).
 *   The design omitted these required fields. The page exposes inputs for them.
 */
import { apiClient } from "@/shared/services/api";
import {
  padronCargaPreviewSchema,
  versionPadronReadSchema,
  type PadronCargaPreview,
  type VersionPadronRead,
} from "../types";

export interface SyncMoodleInput {
  materia_id: string;
  cohorte_id: string;
  course_id: number;
  moodle_base_url: string;
  moodle_token: string;
}

export async function cargarPadronPreview(
  file: File,
  cohorteId: string,
  materiaId: string
): Promise<PadronCargaPreview> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<unknown>(
    `/api/v1/padron/cargar?materia_id=${materiaId}&cohorte_id=${cohorteId}&confirmar=false`,
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return padronCargaPreviewSchema.parse(data);
}

export async function confirmarCargaPadron(
  file: File,
  cohorteId: string,
  materiaId: string
): Promise<VersionPadronRead> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<unknown>(
    `/api/v1/padron/cargar?materia_id=${materiaId}&cohorte_id=${cohorteId}&confirmar=true`,
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return versionPadronReadSchema.parse(data);
}

export async function syncMoodle(input: SyncMoodleInput): Promise<VersionPadronRead> {
  const { data } = await apiClient.post<unknown>("/api/v1/padron/sync-moodle", input);
  return versionPadronReadSchema.parse(data);
}
