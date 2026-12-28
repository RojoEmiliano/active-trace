import { fechaHora } from "@/shared/utils/fechas";
import { useEncuentrosAdmin } from "../hooks/useEncuentrosAdmin";
import type { InstanciaEncuentroAdmin } from "../types";

const ESTADO_LABELS: Record<string, string> = {
  programado: "Programado",
  realizado: "Realizado",
  cancelado: "Cancelado",
};

const ESTADO_COLORS: Record<string, string> = {
  programado: "bg-blue-100 text-blue-700",
  realizado: "bg-green-100 text-green-700",
  cancelado: "bg-neutral-100 text-neutral-500",
};

export function EncuentrosAdminPage() {
  const { data, isLoading, isError, refetch } = useEncuentrosAdmin();

  const encuentros: InstanciaEncuentroAdmin[] = data ?? [];

  return (
    <div className="max-w-5xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Encuentros</h1>
        <p className="text-sm text-neutral-500 mt-1">Vista administrativa de instancias de encuentro.</p>
      </div>

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando encuentros...</p>
      )}

      {isError && (
        <div className="text-center py-8">
          <p className="text-sm text-red-600 mb-3">Error al cargar los encuentros.</p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {!isLoading && !isError && encuentros.length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay encuentros registrados.</p>
      )}

      {!isLoading && !isError && encuentros.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Fecha y hora</th>
                <th className="px-4 py-3 text-left font-medium">Estado</th>
                <th className="px-4 py-3 text-left font-medium">Meet URL</th>
                <th className="px-4 py-3 text-left font-medium">Video</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {encuentros.map((e) => (
                <tr key={e.id} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700">
                    {fechaHora(e.fecha_hora)}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${ESTADO_COLORS[e.estado] ?? "bg-neutral-100 text-neutral-600"}`}>
                      {ESTADO_LABELS[e.estado] ?? e.estado}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {e.meet_url ? (
                      <a
                        href={e.meet_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-blue-600 hover:underline text-xs"
                      >
                        Abrir Meet
                      </a>
                    ) : (
                      <span className="text-neutral-400 text-xs">—</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {e.video_url ? (
                      <a
                        href={e.video_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-blue-600 hover:underline text-xs"
                      >
                        Ver video
                      </a>
                    ) : (
                      <span className="text-neutral-400 text-xs">—</span>
                    )}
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
