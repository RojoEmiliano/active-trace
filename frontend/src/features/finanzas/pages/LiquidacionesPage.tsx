import { useState } from "react";
import { Link } from "react-router-dom";
import { useLiquidaciones, useKpis, useCalcularPeriodo, useCerrarPeriodo } from "../hooks/useLiquidaciones";
import { useCohortes } from "@/shared/hooks";
import { ConfirmModal } from "@/shared/components/ConfirmModal";

function formatPesos(n: number) {
  return new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS" }).format(n);
}

export function LiquidacionesPage() {
  const [cohorteId, setCohorteId] = useState("");
  const [periodo, setPeriodo] = useState(() => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  });
  const [confirmCerrarOpen, setConfirmCerrarOpen] = useState(false);

  const { data: cohortes, isLoading: cargandoCohortes } = useCohortes();
  const { data: liquidaciones, isLoading: cargandoLiq } = useLiquidaciones(cohorteId, periodo);
  const { data: kpis, isLoading: cargandoKpis } = useKpis(cohorteId, periodo);

  const calcularMutation = useCalcularPeriodo();
  const cerrarMutation = useCerrarPeriodo();

  const hayDatos = !!liquidaciones && liquidaciones.length > 0;
  const hayCerradas = hayDatos && liquidaciones.some((l) => l.estado === "cerrada");
  const hayAbiertas = hayDatos && liquidaciones.some((l) => l.estado === "abierta");

  function handleCalcular() {
    if (!cohorteId || !periodo) return;
    calcularMutation.mutate({ cohorte_id: cohorteId, periodo });
  }

  function handleCerrar() {
    if (!cohorteId || !periodo) return;
    setConfirmCerrarOpen(true);
  }

  function handleCerrarConfirmed() {
    setConfirmCerrarOpen(false);
    cerrarMutation.mutate({ cohorte_id: cohorteId, periodo });
  }

  return (
    <div className="max-w-5xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Liquidaciones</h1>
        <div className="flex gap-3 text-sm">
          <Link to="/liquidaciones/grilla" className="text-blue-600 hover:underline">
            Grilla salarial
          </Link>
          <Link to="/liquidaciones/facturas" className="text-blue-600 hover:underline">
            Facturas
          </Link>
          <Link to="/liquidaciones/historial" className="text-blue-600 hover:underline">
            Historial
          </Link>
        </div>
      </div>

      {/* Filtros */}
      <div className="flex gap-4 mb-6">
        <div className="flex-1">
          <label htmlFor="cohorte" className="block text-sm font-medium text-neutral-700 mb-1">
            Cohorte
          </label>
          <select
            id="cohorte"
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
        <div className="w-40">
          <label htmlFor="periodo" className="block text-sm font-medium text-neutral-700 mb-1">
            Período (AAAA-MM)
          </label>
          <input
            id="periodo"
            value={periodo}
            onChange={(e) => setPeriodo(e.target.value)}
            placeholder="2026-06"
            pattern="\d{4}-\d{2}"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
        </div>
      </div>

      {/* KPIs */}
      {cohorteId && periodo && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 mb-6">
          {cargandoKpis ? (
            <p className="col-span-5 text-sm text-neutral-400 text-center py-4">Cargando KPIs...</p>
          ) : kpis ? (
            <>
              <KpiCard label="Total General" value={formatPesos(kpis.total_general)} color="blue" />
              <KpiCard label="Total NEXO" value={formatPesos(kpis.total_nexo)} color="yellow" />
              <KpiCard label="Total Facturantes" value={formatPesos(kpis.total_facturantes)} color="gray" />
              <KpiCard label="Docentes Liquidados" value={String(kpis.docentes_liquidados)} color="green" />
              <KpiCard label="Docentes Facturantes" value={String(kpis.docentes_facturantes)} color="gray" />
            </>
          ) : null}
        </div>
      )}

      {/* Acciones */}
      {cohorteId && periodo && (
        <div className="flex flex-col gap-2 mb-4">
          <div className="flex gap-3">
          <button
            onClick={handleCalcular}
            disabled={hayCerradas || calcularMutation.isPending}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {calcularMutation.isPending ? "Calculando..." : "Calcular"}
          </button>
          {hayAbiertas && (
            <button
              onClick={handleCerrar}
              disabled={cerrarMutation.isPending}
              className="px-4 py-2 bg-orange-600 text-white rounded-lg text-sm font-medium hover:bg-orange-700 disabled:opacity-50"
            >
              {cerrarMutation.isPending ? "Cerrando..." : "Cerrar período"}
            </button>
          )}
          </div>
          {calcularMutation.isError && (
            <p className="text-sm text-red-600">
              Error: {(calcularMutation.error as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "No se pudo calcular el período."}
            </p>
          )}
          {cerrarMutation.isError && (
            <p className="text-sm text-red-600">
              Error: {(cerrarMutation.error as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "No se pudo cerrar el período."}
            </p>
          )}
        </div>
      )}

      {/* Tabla */}
      {cohorteId && periodo && (
        <>
          {cargandoLiq && (
            <p className="text-sm text-neutral-400 py-8 text-center">Cargando liquidaciones...</p>
          )}
          {!cargandoLiq && (!liquidaciones || liquidaciones.length === 0) && (
            <p className="text-sm text-neutral-400 py-8 text-center">
              No hay liquidaciones para este período. Hacé clic en "Calcular" para generarlas.
            </p>
          )}
          {!cargandoLiq && liquidaciones && liquidaciones.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
                <thead className="bg-neutral-50 text-neutral-600 text-left">
                  <tr>
                    <th className="px-4 py-3 font-medium">Docente</th>
                    <th className="px-4 py-3 font-medium">Rol</th>
                    <th className="px-4 py-3 font-medium text-right">Base</th>
                    <th className="px-4 py-3 font-medium text-right">Plus</th>
                    <th className="px-4 py-3 font-medium text-right">Total</th>
                    <th className="px-4 py-3 font-medium">Etiquetas</th>
                    <th className="px-4 py-3 font-medium">Estado</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {liquidaciones.map((liq) => (
                    <tr key={liq.id} className="hover:bg-neutral-50">
                      <td className="px-4 py-3 text-neutral-700">{liq.usuario_apellidos}, {liq.usuario_nombre}</td>
                      <td className="px-4 py-3 text-neutral-700">{liq.rol}</td>
                      <td className="px-4 py-3 text-right">{formatPesos(liq.monto_base)}</td>
                      <td className="px-4 py-3 text-right">{formatPesos(liq.monto_plus)}</td>
                      <td className="px-4 py-3 text-right font-semibold">{formatPesos(liq.total)}</td>
                      <td className="px-4 py-3">
                        <div className="flex gap-1 flex-wrap">
                          {liq.es_nexo && (
                            <span className="px-1.5 py-0.5 bg-yellow-100 text-yellow-700 rounded text-xs font-medium">
                              NEXO
                            </span>
                          )}
                          {liq.excluido_por_factura && (
                            <span className="px-1.5 py-0.5 bg-neutral-200 text-neutral-600 rounded text-xs">
                              facturante
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                            liq.estado === "cerrada"
                              ? "bg-green-100 text-green-700"
                              : "bg-blue-100 text-blue-700"
                          }`}
                        >
                          {liq.estado}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {!cohorteId || !periodo ? (
        <p className="text-sm text-neutral-400 py-12 text-center">
          Seleccioná una cohorte y un período para ver las liquidaciones.
        </p>
      ) : null}

      <ConfirmModal
        isOpen={confirmCerrarOpen}
        onClose={() => setConfirmCerrarOpen(false)}
        onConfirm={handleCerrarConfirmed}
        title={`¿Cerrar el período ${periodo}?`}
        description="Esta acción es irreversible. Una vez cerrado, el período no puede volver a modificarse."
        confirmLabel="Cerrar período"
        isDestructive
      />
    </div>
  );
}

function KpiCard({ label, value, color }: { label: string; value: string; color: string }) {
  const colorMap: Record<string, string> = {
    blue: "bg-blue-50 border-blue-200 text-blue-800",
    yellow: "bg-yellow-50 border-yellow-200 text-yellow-800",
    green: "bg-green-50 border-green-200 text-green-800",
    gray: "bg-neutral-50 border-neutral-200 text-neutral-700",
  };

  return (
    <div className={`border rounded-lg p-3 ${colorMap[color] ?? colorMap["gray"]}`}>
      <p className="text-xs font-medium opacity-70">{label}</p>
      <p className="text-lg font-bold mt-1">{value}</p>
    </div>
  );
}
