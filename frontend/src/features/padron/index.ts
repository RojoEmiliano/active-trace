/**
 * features/padron/index.ts — Public barrel for the padron feature.
 */
export { PadronImportPage } from "./pages/PadronImportPage";
export { usePadronPreview, useConfirmarPadron, useSyncMoodle } from "./hooks/usePadron";
export type { PadronCargaPreview, VersionPadronRead, PadronSyncResponse } from "./types";
