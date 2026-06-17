/**
 * features/comision/pages/NotasFinalesPage.tsx
 *
 * Muestra las notas finales de los alumnos para una materia/cohorte,
 * con botón para exportar a CSV.
 *
 * Ruta: /comision/:cohorteId/:materiaId/notas-finales
 * Permiso requerido: atrasados:ver (guard en router)
 */
import { useState } from "react";
import { useParams } from "react-router-dom";
import { BackToHub } from "../components/BackToHub";
import { useNotasFinales } from "../hooks/useAnalisis";
import { getNotasFinalesCSV } from "../services/analisisService";

export function NotasFinalesPage() {
  const { cohorteId = "", materiaId = "" } = useParams<{
    cohorteId: string;
    materiaId: string;
  }>();
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const { data, isLoading, isError, error, refetch } = useNotasFinales(
    cohorteId,
    materiaId
  );

  async function handleExportCSV() {
    if (!cohorteId || !materiaId) return;
    setExporting(true);
    setExportError(null);
    try {
      const blob = await getNotasFinalesCSV({ cohorteId, materiaId });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `notas_finales_${materiaId}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setExportError("Error al exportar el CSV. Intentá de nuevo.");
    } finally {
      setExporting(false);
    }
  }

  return (
    <div>
      <BackToHub />
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-bold text-neutral-800">
            Notas Finales
          </h1>
          <p className="text-sm text-neutral-500 mt-0.5">
            Notas finales de los alumnos para actas de cierre de materia.
          </p>
        </div>
        {data && data.length > 0 && (
          <div className="flex flex-col items-end gap-1">
            <button
              onClick={() => void handleExportCSV()}
              disabled={exporting}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {exporting ? "Exportando..." : "Exportar CSV"}
            </button>
            {exportError && (
              <p className="text-xs text-red-600">{exportError}</p>
            )}
          </div>
        )}
      </div>

      {isLoading && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          Cargando notas finales...
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            {error instanceof Error
              ? error.message
              : "Error al cargar las notas finales."}
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {data && data.length === 0 && (
        <div className="text-center py-12 text-neutral-400 text-sm">
          No hay notas finales registradas para esta materia.
        </div>
      )}

      {data && data.length > 0 && (
        <div className="border border-neutral-200 rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-neutral-50 text-left text-neutral-600">
                <th className="px-4 py-3 font-medium">Apellido y Nombre</th>
                <th className="px-4 py-3 font-medium">Actividades</th>
                <th className="px-4 py-3 font-medium text-center">
                  Promedio
                </th>
                <th className="px-4 py-3 font-medium text-center">
                  Estado Final
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {data.map((alumno) => (
                <tr
                  key={alumno.entrada_padron_id}
                  className="hover:bg-neutral-50"
                >
                  <td className="px-4 py-3 font-medium text-neutral-800">
                    {alumno.apellidos}, {alumno.nombre}
                  </td>
                  <td className="px-4 py-3 text-neutral-600">
                    {alumno.actividades.join(", ")}
                  </td>
                  <td className="px-4 py-3 text-center text-neutral-600">
                    {alumno.nota_promedio !== null
                      ? alumno.nota_promedio.toFixed(2)
                      : "—"}
                  </td>
                  <td className="px-4 py-3 text-center">
                    <span
                      className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${
                        alumno.aprobado_final
                          ? "bg-green-100 text-green-700"
                          : "bg-yellow-100 text-yellow-700"
                      }`}
                    >
                      {alumno.aprobado_final ? "Aprobado" : "Pendiente"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
