/**
 * features/padron/hooks/usePadron.ts — TanStack Query mutation hooks for padron.
 */
import { useMutation } from "@tanstack/react-query";
import {
  cargarPadronPreview,
  confirmarCargaPadron,
  syncMoodle,
  type SyncMoodleInput,
} from "../services/padronService";
import type { PadronCargaPreview, VersionPadronRead } from "../types";

interface CargarPadronVars {
  file: File;
  cohorteId: string;
  materiaId: string;
}

export function usePadronPreview() {
  return useMutation<PadronCargaPreview, Error, CargarPadronVars>({
    mutationFn: ({ file, cohorteId, materiaId }) =>
      cargarPadronPreview(file, cohorteId, materiaId),
  });
}

export function useConfirmarPadron() {
  return useMutation<VersionPadronRead, Error, CargarPadronVars>({
    mutationFn: ({ file, cohorteId, materiaId }) =>
      confirmarCargaPadron(file, cohorteId, materiaId),
  });
}

export function useSyncMoodle() {
  return useMutation<VersionPadronRead, Error, SyncMoodleInput>({
    mutationFn: (input) => syncMoodle(input),
  });
}
