/**
 * features/comision/pages/ImportarCalificacionesPage.tsx
 *
 * FL-02 paso 3: PROFESOR sube archivo del LMS, ve las actividades detectadas
 * y selecciona cuáles incluir en el análisis.
 *
 * Paso 1 (preview): sube el archivo → backend retorna actividades detectadas.
 * Paso 2 (confirmar): re-envía el mismo archivo con las actividades seleccionadas
 *   → backend persiste calificaciones → redirige a /atrasados.
 *
 * asignacion_id y cohorte se resuelven desde las asignaciones vigentes del docente,
 * porque la URL solo expone materiaId (/comision/:materiaId/importar).
 *
 * Permiso requerido: calificaciones:importar (guard en router)
 */
import { useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { BackToHub } from "../components/BackToHub";
import { FileUploadZone } from "../components/FileUploadZone";
import { ActividadSelector } from "../components/ActividadSelector";
import { useImportarCalificaciones } from "../hooks/useImportarCalificaciones";
import { useConfirmarImportacion } from "../hooks/useConfirmarImportacion";
import { useAsignacionVigente } from "../hooks/useAsignacionVigente";
import type { ImportarResponse } from "../types";

export function ImportarCalificacionesPage() {
  const { materiaId = "" } = useParams<{ materiaId: string }>();
  const asignacion = useAsignacionVigente(materiaId);
  const asignacionId = asignacion?.id ?? "";
  const navigate = useNavigate();

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportarResponse | null>(null);
  const [selectedActividades, setSelectedActividades] = useState<string[]>([]);

  const previewMutation = useImportarCalificaciones();
  const confirmarMutation = useConfirmarImportacion();

  // The API explains what is wrong with the file (missing email column, encoding...).
  const respuesta = (previewMutation.error as { response?: { data?: { detail?: unknown }; status?: number } } | null)
    ?.response;
  const detalle =
    respuesta?.status === 422 && typeof respuesta.data?.detail === "string"
      ? respuesta.data.detail
      : null;

  function handleFileSelected(file: File) {
    setSelectedFile(file);
    setImportResult(null);
    setSelectedActividades([]);
    previewMutation.reset();
    confirmarMutation.reset();
  }

  async function handleUpload() {
    if (!selectedFile || !asignacionId) return;
    try {
      const result = await previewMutation.mutateAsync({
        materiaId,
        asignacionId,
        file: selectedFile,
      });
      setImportResult(result);
      setSelectedActividades(result.actividades.map((a) => a.nombre));
    } catch {
      // previewMutation.isError is now true — JSX renders the error message
    }
  }

  async function handleConfirmar() {
    if (selectedActividades.length === 0 || !selectedFile || !materiaId) return;
    try {
      await confirmarMutation.mutateAsync({
        materiaId,
        asignacionId,
        actividades: selectedActividades,
        file: selectedFile,
      });
      void navigate(
        asignacion?.cohorte_id
          ? `/comision/${asignacion.cohorte_id}/${materiaId}/atrasados`
          : "/comision"
      );
    } catch {
      // confirmarMutation.isError is now true — JSX renders the error message
    }
  }

  return (
    <div className="max-w-2xl">
      <BackToHub />
      <h1 className="text-xl font-bold text-neutral-800 mb-1">
        Importar Calificaciones
      </h1>
      <p className="text-sm text-neutral-500 mb-6">
        Subí el archivo exportado del LMS para analizar el estado de tu comisión.
      </p>

      <section className="mb-6">
        <h2 className="text-sm font-semibold text-neutral-700 mb-2">
          1. Seleccionar archivo
        </h2>
        <FileUploadZone
          onFileSelected={handleFileSelected}
          disabled={previewMutation.isPending}
          selectedFileName={selectedFile?.name ?? null}
        />
      </section>

      {selectedFile && !importResult && (
        <div className="mb-6">
          <button
            onClick={() => { void handleUpload(); }}
            disabled={previewMutation.isPending || !asignacionId}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {previewMutation.isPending ? "Procesando..." : "Subir archivo"}
          </button>
          {previewMutation.isError && (
            <p className="mt-2 text-sm text-red-600">
              {detalle ?? "Error al subir el archivo. Intentá de nuevo."}
            </p>
          )}
        </div>
      )}

      {importResult && (
        <>
          <section className="mb-6">
            <h2 className="text-sm font-semibold text-neutral-700 mb-2">
              2. Seleccionar actividades a incluir
            </h2>
            <p className="text-xs text-neutral-400 mb-3">
              {importResult.actividades.length} actividades disponibles.
            </p>
            <ActividadSelector
              actividades={importResult.actividades}
              selected={selectedActividades}
              onChange={setSelectedActividades}
            />
          </section>

          <button
            onClick={() => { void handleConfirmar(); }}
            disabled={confirmarMutation.isPending || selectedActividades.length === 0}
            className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {confirmarMutation.isPending
              ? "Confirmando..."
              : `Confirmar importación (${selectedActividades.length} actividades)`}
          </button>

          {confirmarMutation.isError && (
            <p className="mt-2 text-sm text-red-600">
              Error al confirmar. Intentá de nuevo.
            </p>
          )}
        </>
      )}
    </div>
  );
}
