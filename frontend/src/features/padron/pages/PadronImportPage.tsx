/**
 * features/padron/pages/PadronImportPage.tsx — FL-02: carga padrón CSV/XLSX.
 * Permiso requerido: padron:cargar (guard en router).
 * DESVIACIÓN: sync-moodle requiere course_id, moodle_base_url, moodle_token (ver PadronSyncMoodleInput).
 */
import { fechaHora } from "@/shared/utils/fechas";
import { useState, useMemo, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileUploadZone } from "@/features/comision/components/FileUploadZone";
import { useMaterias, useCohortes } from "@/shared/hooks";
import { usePadronPreview, useConfirmarPadron, useSyncMoodle } from "../hooks/usePadron";
import type { PadronCargaPreview, VersionPadronRead } from "../types";
import { apiClient } from "@/shared/services/api";

interface AsignacionRelacion {
  materia_id: string | null;
  cohorte_id: string | null;
}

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

  const { data: todasAsignaciones } = useQuery<AsignacionRelacion[]>({
    queryKey: ["padron", "asignaciones-relaciones"],
    queryFn: async () => {
      const { data } = await apiClient.get<AsignacionRelacion[]>("/api/v1/asignaciones/");
      return data;
    },
    staleTime: 2 * 60 * 1000,
  });

  // Si el set resultante está vacío (cohorte sin asignaciones) → null = mostrar todo
  const cohortesPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || !materiaId) return null;
    const set = new Set(
      todasAsignaciones.filter(a => a.materia_id === materiaId && a.cohorte_id).map(a => a.cohorte_id as string)
    );
    return set.size > 0 ? set : null;
  }, [todasAsignaciones, materiaId]);

  const materiasPermitidas = useMemo<Set<string> | null>(() => {
    if (!todasAsignaciones || !cohorteId) return null;
    const set = new Set(
      todasAsignaciones.filter(a => a.cohorte_id === cohorteId && a.materia_id).map(a => a.materia_id as string)
    );
    return set.size > 0 ? set : null;
  }, [todasAsignaciones, cohorteId]);

  useEffect(() => {
    if (materiaId && materiasPermitidas && !materiasPermitidas.has(materiaId)) setMateriaId("");
  }, [materiasPermitidas, materiaId]);

  useEffect(() => {
    if (cohorteId && cohortesPermitidas && !cohortesPermitidas.has(cohorteId)) setCohorteId("");
  }, [cohortesPermitidas, cohorteId]);

  const materiasFiltradas = materias?.filter(m => !materiasPermitidas || materiasPermitidas.has(m.id)) ?? [];
  const cohortesFiltradas = cohortes?.filter(c => !cohortesPermitidas || cohortesPermitidas.has(c.id)) ?? [];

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
            {cohortesFiltradas.map((c) => (
              <option key={c.id} value={c.id}>{c.nombre} ({c.anio})</option>
            ))}
          </select>
          {cohortesPermitidas !== null && (
            <p className="mt-1 text-xs text-neutral-400">{cohortesFiltradas.length} disponible{cohortesFiltradas.length !== 1 ? "s" : ""}</p>
          )}
        </div>
        <div>
          <label className="block text-sm font-medium text-neutral-700 mb-1">Materia</label>
          <select
            value={materiaId}
            onChange={(e) => setMateriaId(e.target.value)}
            className="w-full border border-neutral-300 rounded-md px-3 py-2 text-sm"
          >
            <option value="">Seleccioná una materia</option>
            {materiasFiltradas.map((m) => (
              <option key={m.id} value={m.id}>{m.nombre}</option>
            ))}
          </select>
          {materiasPermitidas !== null && (
            <p className="mt-1 text-xs text-neutral-400">{materiasFiltradas.length} disponible{materiasFiltradas.length !== 1 ? "s" : ""}</p>
          )}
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
            <p className="mt-2 text-sm text-red-600">
              {(previewMutation.error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
                ?? previewMutation.error?.message
                ?? "Error al previsualizar. Intentá de nuevo."}
            </p>
          )}
        </div>
      )}

      {/* Preview results */}
      {preview && !version && (
        <section className="border border-neutral-200 rounded-lg p-4 bg-neutral-50">
          <div className="flex items-center justify-between mb-3">
            <p className="text-sm font-semibold text-neutral-700">
              {preview.filas} alumno{preview.filas !== 1 ? "s" : ""} detectado{preview.filas !== 1 ? "s" : ""}
              {preview.filas > 10 && <span className="font-normal text-neutral-400"> — mostrando primeros 10</span>}
            </p>
          </div>

          {preview.warnings.length > 0 && (
            <ul className="mb-3 text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded p-2 list-disc list-inside">
              {preview.warnings.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          )}

          {preview.preview.length > 0 && (
            <div className="overflow-x-auto rounded border border-neutral-200 mb-4">
              <table className="w-full text-xs">
                <thead className="bg-neutral-100 text-neutral-600">
                  <tr>
                    {Object.keys(preview.preview[0]).map((col) => (
                      <th key={col} className="px-3 py-2 text-left font-medium capitalize">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100 bg-white">
                  {preview.preview.map((row, i) => (
                    <tr key={i} className="hover:bg-neutral-50">
                      {Object.values(row).map((val, j) => (
                        <td key={j} className="px-3 py-2 text-neutral-700">{String(val ?? "")}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <button
            onClick={() => { void handleConfirmar(); }}
            disabled={confirmarMutation.isPending}
            className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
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
          Padrón cargado correctamente. Versión activa desde {fechaHora(version.cargado_at)}.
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
