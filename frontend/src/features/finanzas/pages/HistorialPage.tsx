import { useState } from "react";
import { Link } from "react-router-dom";
import { useHistorial } from "../hooks/useLiquidaciones";
import { useCohortes } from "@/features/admin/hooks/useAdmin";

export function HistorialPage() {
  const [cohorteId, setCohorteId] = useState("");
  const { data: cohortes, isLoading: cargandoCohortes } = useCohortes();
  const { data: historial, isLoading } = useHistorial(cohorteId);

  function formatPesos(n: number) {
    return new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS" }).format(n);
  }

  return (
    <div className="max-w-3xl">
      <Link to="/liquidaciones" className="inline-flex items-center gap-1 text-sm text-blue-600 hover:underline mb-4">
        ← Volver a Liquidaciones
      </Link>
      <h1 className="text-xl font-bold text-neutral-800 mb-6">Historial de liquidaciones</h1>

      <div className="mb-6 w-72">
        <label htmlFor="cohorte-hist" className="block text-sm font-medium text-neutral-700 mb-1">
          Cohorte
        </label>
        <select
          id="cohorte-hist"
          value={cohorteId}
          onChange={(e) => setCohorteId(e.target.value)}
          className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          disabled={cargandoCohortes}
        >
          <option value="">Seleccioná una cohorte</option>
          {cohortes?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nombre}
            </option>
          ))}
        </select>
      </div>

      {!cohorteId && (
        <p className="text-sm text-neutral-400 py-8 text-center">
          Seleccioná una cohorte para ver el historial de períodos.
        </p>
      )}

      {cohorteId && isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando historial...</p>
      )}

      {cohorteId && !isLoading && (!historial || historial.length === 0) && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay períodos registrados para esta cohorte.</p>
      )}

      {cohorteId && !isLoading && historial && historial.length > 0 && (
        <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
          <thead className="bg-neutral-50 text-neutral-600 text-left">
            <tr>
              <th className="px-4 py-3 font-medium">Período</th>
              <th className="px-4 py-3 font-medium">Estado</th>
              <th className="px-4 py-3 font-medium text-right">Total consolidado</th>
              <th className="px-4 py-3 font-medium">Cerrado</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {historial.map((h) => (
              <tr key={`${h.cohorte_id}-${h.periodo}`} className="hover:bg-neutral-50">
                <td className="px-4 py-3 font-medium">{h.periodo}</td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      h.estado === "cerrada"
                        ? "bg-green-100 text-green-700"
                        : "bg-blue-100 text-blue-700"
                    }`}
                  >
                    {h.estado}
                  </span>
                </td>
                <td className="px-4 py-3 text-right font-semibold">{formatPesos(h.total_consolidado)}</td>
                <td className="px-4 py-3 text-neutral-400 text-xs">
                  {h.cerrada_at ? new Date(h.cerrada_at).toLocaleDateString("es-AR") : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
