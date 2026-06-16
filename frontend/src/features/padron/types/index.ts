/**
 * features/padron/types/index.ts — Zod schemas and TypeScript types for the padron feature.
 *
 * Field names verified against backend/app/schemas/padron.py (C-09).
 *
 * Deviations from design.md:
 * - PadronCargaPreview: backend returns { filas, warnings, preview } — not { total_detectados, muestra, advertencias }
 * - VersionPadronRead: backend returns { id, tenant_id, materia_id, cohorte_id, cargado_por, cargado_at, activa }
 *   — no `version` or `total_entradas` fields
 * - EntradaPadronRead: has { id, version_id, usuario_id, nombre, apellidos, comision } — no email, no legajo
 * - PadronSyncMoodleInput: requires course_id, moodle_base_url, moodle_token in addition to materia_id/cohorte_id
 */
import { z } from "zod";

export const entradaPadronSchema = z.object({
  id: z.string().uuid(),
  version_id: z.string().uuid(),
  usuario_id: z.string().uuid().nullable(),
  nombre: z.string(),
  apellidos: z.string(),
  comision: z.string().nullable(),
});

export const padronCargaPreviewSchema = z.object({
  filas: z.number().int(),
  warnings: z.array(z.string()),
  preview: z.array(z.record(z.string(), z.unknown())),
});

export const versionPadronReadSchema = z.object({
  id: z.string().uuid(),
  tenant_id: z.string().uuid(),
  materia_id: z.string().uuid(),
  cohorte_id: z.string().uuid(),
  cargado_por: z.string().uuid(),
  cargado_at: z.string(),
  activa: z.boolean(),
});

export const padronSyncResponseSchema = versionPadronReadSchema;

export type EntradaPadron = z.infer<typeof entradaPadronSchema>;
export type PadronCargaPreview = z.infer<typeof padronCargaPreviewSchema>;
export type VersionPadronRead = z.infer<typeof versionPadronReadSchema>;
export type PadronSyncResponse = z.infer<typeof padronSyncResponseSchema>;
