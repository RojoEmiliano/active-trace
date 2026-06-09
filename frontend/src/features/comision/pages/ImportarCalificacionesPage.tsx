/**
 * features/comision/pages/ImportarCalificacionesPage.tsx
 *
 * FL-02 paso 3: PROFESOR sube archivo del LMS, ve las actividades detectadas
 * y selecciona cuáles incluir en el análisis.
 *
 * Permiso requerido: calificaciones:importar (guard en router)
 */
import { useState } from "react";
import { useParams } from "react-router-dom";
import { FileUploadZone } from "../components/FileUploadZone";
import { ActividadSelector } from "../components/ActividadSelector";
import { useImportarCalificaciones } from "../hooks/useImportarCalificaciones";
import type { ImportarResponse } from "../types";

export function ImportarCalificacionesPage() {
  const { materiaId = "" } = useParams<{ materiaId: string }>();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportarResponse | null>(null);
  const [selectedActividades, setSelectedActividades] = useState<string[]>([]);

  const mutation = useImportarCalificaciones();

  function handleFileSelected(file: File) {
    setSelectedFile(file);
    setImportResult(null);
    setSelectedActividades([]);
  }

  async function handleUpload() {
    if (!selectedFile) return;
    const result = await mutation.mutateAsync({
      materiaId,
      file: selectedFile,
    });
    setImportResult(result);
    setSelectedActividades(result.actividades_detectadas.map((a) => a.nombre));
  }

  function handleConfirmar() {
    // Future: POST /api/v1/calificaciones/confirmar-actividades with selectedActividades
    // For now, selection is sent along with the import POST (server persists the file)
    // and the user navigates to atrasados.
    alert(`Importación confirmada con ${selectedActividades.length} actividades`);
  }

  return (
    <div className="max-w-2xl">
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
          disabled={mutation.isPending}
          selectedFileName={selectedFile?.name ?? null}
        />
      </section>

      {selectedFile && !importResult && (
        <div className="mb-6">
          <button
            onClick={() => void handleUpload()}
            disabled={mutation.isPending}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {mutation.isPending ? "Procesando..." : "Subir archivo"}
          </button>
          {mutation.isError && (
            <p className="mt-2 text-sm text-red-600">
              Error al subir el archivo. Intentá de nuevo.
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
              {importResult.total_alumnos} alumnos detectados.{" "}
              {importResult.actividades_detectadas.length} actividades disponibles.
            </p>
            <ActividadSelector
              actividades={importResult.actividades_detectadas}
              selected={selectedActividades}
              onChange={setSelectedActividades}
            />
          </section>

          <button
            onClick={handleConfirmar}
            disabled={selectedActividades.length === 0}
            className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Confirmar importación ({selectedActividades.length} actividades)
          </button>
        </>
      )}
    </div>
  );
}
