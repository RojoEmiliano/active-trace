/**
 * features/padron/pages/PadronImportPage.tsx — FL-02: carga padrón CSV/XLSX.
 * Permiso requerido: padron:cargar (guard en router).
 * DESVIACIÓN: sync-moodle requiere course_id, moodle_base_url, moodle_token (ver PadronSyncMoodleInput).
 */
import { useState } from "react";
import { FileUploadZone } from "@/features/comision/components/FileUploadZone";
import { useMaterias, useCohortes } from "@/shared/hooks";
import { usePadronPreview, useConfirmarPadron, useSyncMoodle } from "../hooks/usePadron";
import type { PadronCargaPreview, VersionPadronRead } from "../types";

export function PadronImportPage() {
  const [cohorteId, setCohorteId] = useState("");
  const [materiaId, setMateriaId] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<PadronCargaPreview | null>(null);
  const [version, setVersion] = useState<VersionPadronRead | null>(null);

  // Moodle sync fields
  const [courseId, setCourseId] = useState("");
  const [moodleUrl, setMoodleUrl] = useState("");
  const [moodleToken, setMoodleToken] = useState("");

  const { data: cohortes } = useCohortes();
  const { data: materias } = useMaterias();

  const previewMutation = usePadronPreview();
  const confirmarMutation = useConfirmarPadron();
  const syncMutation = useSyncMoodle();

  function handleFileSelected(file: File) {
    setSelectedFile(file);
    setPreview(null);
    setVersion(null);
    previewMutation.reset();
    confirmarMutation.reset();
  }

  async function handlePreview() {
    if (!selectedFile || !cohorteId || !materiaId) return;
    try {
      const result = await previewMutation.mutateAsync({ file: selectedFile, cohorteId, materiaId });
      setPreview(result);
    } catch { /* previewMutation.isError renders the error */ }
  }

  async function handleConfirmar() {
    if (!selectedFile || !cohorteId || !materiaId) return;
    try {
      const result = await confirmarMutation.mutateAsync({ file: selectedFile, cohorteId, materiaId });
      setVersion(result);
      setPreview(null);
    } catch { /* confirmarMutation.isError renders the error */ }
  }

  async function handleSync() {
    if (!cohorteId || !materiaId || !courseId || !moodleUrl || !moodleToken) return;
    const courseIdNum = parseInt(courseId, 10);
    if (isNaN(courseIdNum) || courseIdNum <= 0) return;
    try {
      await syncMutation.mutateAsync({
        materia_id: materiaId,
        cohorte_id: cohorteId,
        course_id: courseIdNum,
        moodle_base_url: moodleUrl,
        moodle_token: moodleToken,
      });
    } catch { /* syncMutation.isError renders the error */ }
  }

  const canPreview = !!selectedFile && !!cohorteId && !!materiaId;

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-neutral-800 mb-1">Importar Padrón de Alumnos</h1>
        <p className="text-sm text-neutral-500">Cargá el padrón CSV/XLSX para una materia y cohorte.</p>
      </div>

      {/* Selects */}
      <section className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-neutral-700 mb-1">Cohorte</label>
          <select
            value={cohorteId}
            onChange={(e) => setCohorteId(e.target.value)}
            className="w-full border border-neutral-300 rounded-md px-3 py-2 text-sm"
          >
            <option value="">Seleccioná una cohorte</option>
            {cohortes?.map((c) => (
              <option key={c.id} value={c.id}>{c.nombre} ({c.anio})</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-neutral-700 mb-1">Materia</label>
          <select
            value={materiaId}
            onChange={(e) => setMateriaId(e.target.value)}
            className="w-full border border-neutral-300 rounded-md px-3 py-2 text-sm"
          >
            <option value="">Seleccioná una materia</option>
            {materias?.map((m) => (
              <option key={m.id} value={m.id}>{m.nombre}</option>
            ))}
          </select>
        </div>
      </section>

      {/* File upload */}
      <section>
        <h2 className="text-sm font-semibold text-neutral-700 mb-2">1. Seleccionar archivo</h2>
        <FileUploadZone
          onFileSelected={handleFileSelected}
          disabled={previewMutation.isPending}
          selectedFileName={selectedFile?.name ?? null}
        />
      </section>

      {/* Preview button */}
      {selectedFile && !preview && !version && (
        <div>
          <button
            onClick={() => { void handlePreview(); }}
            disabled={!canPreview || previewMutation.isPending}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {previewMutation.isPending ? "Procesando..." : "Previsualizar"}
          </button>
          {previewMutation.isError && (
            <p className="mt-2 text-sm text-red-600">Error al previsualizar. Intentá de nuevo.</p>
          )}
        </div>
      )}

      {/* Preview results */}
      {preview && !version && (
        <section className="border border-neutral-200 rounded-lg p-4 bg-neutral-50">
          <p className="text-sm font-medium text-neutral-700 mb-1">
            {preview.filas} filas detectadas
          </p>
          {preview.warnings.length > 0 && (
            <ul className="mt-2 text-xs text-amber-700 list-disc list-inside">
              {preview.warnings.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          )}
          <button
            onClick={() => { void handleConfirmar(); }}
            disabled={confirmarMutation.isPending}
            className="mt-4 px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {confirmarMutation.isPending ? "Confirmando..." : "Confirmar carga"}
          </button>
          {confirmarMutation.isError && (
            <p className="mt-2 text-sm text-red-600">Error al confirmar. Intentá de nuevo.</p>
          )}
        </section>
      )}

      {/* Success feedback */}
      {version && (
        <div className="rounded-lg bg-green-50 border border-green-200 p-4 text-sm text-green-800">
          Padrón cargado correctamente. Versión activa desde {new Date(version.cargado_at).toLocaleString()}.
        </div>
      )}

      {/* Sync Moodle section */}
      <section className="border-t border-neutral-200 pt-6">
        <h2 className="text-sm font-semibold text-neutral-700 mb-3">Sincronizar con Moodle</h2>
        <div className="grid grid-cols-2 gap-3 mb-3">
          <input
            type="text"
            placeholder="URL base de Moodle"
            value={moodleUrl}
            onChange={(e) => setMoodleUrl(e.target.value)}
            className="col-span-2 border border-neutral-300 rounded-md px-3 py-2 text-sm"
          />
          <input
            type="text"
            placeholder="Token de Moodle"
            value={moodleToken}
            onChange={(e) => setMoodleToken(e.target.value)}
            className="border border-neutral-300 rounded-md px-3 py-2 text-sm"
          />
          <input
            type="number"
            placeholder="Course ID (Moodle)"
            value={courseId}
            onChange={(e) => setCourseId(e.target.value)}
            className="border border-neutral-300 rounded-md px-3 py-2 text-sm"
          />
        </div>
        <button
          onClick={() => { void handleSync(); }}
          disabled={!cohorteId || !materiaId || !courseId || !moodleUrl || !moodleToken || syncMutation.isPending}
          className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {syncMutation.isPending ? "Sincronizando..." : "Sincronizar con Moodle"}
        </button>
        {syncMutation.isError && (
          <p className="mt-2 text-sm text-red-600">Error al sincronizar con Moodle.</p>
        )}
        {syncMutation.isSuccess && (
          <p className="mt-2 text-sm text-green-600">Sincronización completada correctamente.</p>
        )}
      </section>
    </div>
  );
}
