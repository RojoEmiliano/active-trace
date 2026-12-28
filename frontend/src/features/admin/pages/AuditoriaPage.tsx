import { fechaHora } from "@/shared/utils/fechas";
import { Fragment, useMemo, useState } from "react";
import { useAuditoriaLog } from "../hooks/useAdmin";
import { useUsuariosAdmin } from "@/shared/hooks";
import type { AuditFiltros } from "../types";

export function AuditoriaPage() {
  const [fechaDesde, setFechaDesde] = useState("");
  const [fechaHasta, setFechaHasta] = useState("");
  const [accion, setAccion] = useState("");
  const [usuarioId, setUsuarioId] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const filtros: AuditFiltros = {
    ...(fechaDesde ? { fecha_desde: fechaDesde } : {}),
    ...(fechaHasta ? { fecha_hasta: fechaHasta } : {}),
    ...(accion ? { accion } : {}),
    ...(usuarioId ? { usuario_id: usuarioId } : {}),
  };

  const { data, isLoading, isError, refetch } = useAuditoriaLog(filtros);
  const { data: usuarios } = useUsuariosAdmin();
  const actorMap = useMemo(() => {
    const map: Record<string, string> = {};
    for (const u of usuarios ?? []) {
      map[u.id] = u.email;
    }
    return map;
  }, [usuarios]);

  function toggleExpand(id: string) {
    setExpandedId((prev) => (prev === id ? null : id));
  }

  return (
    <div className="w-full">
      <h1 className="text-xl font-bold text-neutral-800 mb-6">Auditoría</h1>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        <div>
          <label htmlFor="audit-desde" className="block text-xs font-medium text-neutral-600 mb-1">Fecha desde</label>
          <input
            id="audit-desde"
            type="date"
            value={fechaDesde}
            onChange={(e) => setFechaDesde(e.target.value)}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="audit-hasta" className="block text-xs font-medium text-neutral-600 mb-1">Fecha hasta</label>
          <input
            id="audit-hasta"
            type="date"
            value={fechaHasta}
            onChange={(e) => setFechaHasta(e.target.value)}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="audit-accion" className="block text-xs font-medium text-neutral-600 mb-1">Acción</label>
          <input
            id="audit-accion"
            value={accion}
            onChange={(e) => setAccion(e.target.value)}
            placeholder="p.ej. LOGIN"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="audit-usuario" className="block text-xs font-medium text-neutral-600 mb-1">Usuario ID</label>
          <input
            id="audit-usuario"
            value={usuarioId}
            onChange={(e) => setUsuarioId(e.target.value)}
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
        </div>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando eventos...</p>}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar los eventos de auditoría.
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {!isLoading && !isError && (!data || data.length === 0) && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay eventos con los filtros aplicados.</p>
      )}

      {!isLoading && !isError && data && data.length > 0 && (
        <div className="rounded-lg border border-neutral-200 overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600 text-left">
              <tr>
                <th className="px-4 py-3 font-medium">Fecha/Hora</th>
                <th className="px-4 py-3 font-medium">Actor</th>
                <th className="px-4 py-3 font-medium">Acción</th>
                <th className="px-4 py-3 font-medium">Detalle</th>
                <th className="px-4 py-3 font-medium text-right">Filas</th>
                <th className="px-4 py-3 font-medium">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {data.map((log) => (
                <Fragment key={log.id}>
                  <tr className="hover:bg-neutral-50">
                    <td className="px-4 py-3 text-xs font-mono whitespace-nowrap">
                      {fechaHora(log.fecha_hora)}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {log.actor_id
                        ? (actorMap[log.actor_id] ?? `${log.actor_id.slice(0, 8)}…`)
                        : "sistema"}
                    </td>
                    <td className="px-4 py-3 font-medium">{log.accion}</td>
                    <td className="px-4 py-3">
                      {(() => {
                        if (!log.detalle) return <span className="text-xs text-neutral-400">—</span>;
                        const detalleStr = JSON.stringify(log.detalle);
                        return (
                          <button
                            onClick={() => toggleExpand(log.id)}
                            className="text-xs text-neutral-500 hover:text-blue-600 truncate max-w-xs text-left"
                          >
                            {detalleStr.slice(0, 60)}
                            {detalleStr.length > 60 ? "…" : ""}
                          </button>
                        );
                      })()}
                    </td>
                    <td className="px-4 py-3 text-right">{log.filas_afectadas ?? "—"}</td>
                    <td className="px-4 py-3 text-xs text-neutral-400">{log.ip ?? "—"}</td>
                  </tr>
                  {expandedId === log.id && (
                    <tr className="bg-neutral-50">
                      <td colSpan={6} className="px-4 py-3">
                        <pre className="text-xs text-neutral-600 whitespace-pre-wrap break-all">
                          {JSON.stringify(log.detalle, null, 2)}
                        </pre>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
