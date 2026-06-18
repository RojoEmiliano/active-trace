import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { facturaFormSchema, type FacturaForm, type Factura } from "../types";
import { useFacturas, useCreateFactura, useMarcarAbonada, useDeleteFactura } from "../hooks/useFacturas";
import { useUsuariosAdmin } from "@/shared/hooks";
import { ConfirmModal } from "@/shared/components/ConfirmModal";

export function FacturasPage() {
  const [usuarioId, setUsuarioId] = useState("");
  const [periodo, setPeriodo] = useState("");
  const [estado, setEstado] = useState<"" | "pendiente" | "abonada">("");
  const { data: usuarios } = useUsuariosAdmin({ estado: "activo" });
  const [showForm, setShowForm] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [marcarTarget, setMarcarTarget] = useState<Factura | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Factura | null>(null);

  const filtros = {
    ...(usuarioId ? { usuario_id: usuarioId } : {}),
    ...(periodo ? { periodo } : {}),
    ...(estado ? { estado } : {}),
  };

  const { data, isLoading } = useFacturas(filtros);
  const createMutation = useCreateFactura();
  const marcarMutation = useMarcarAbonada();
  const deleteMutation = useDeleteFactura();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FacturaForm>({
    resolver: zodResolver(facturaFormSchema),
    defaultValues: { usuario_id: "", periodo: "", detalle: "" },
  });

  function onSubmit(values: FacturaForm) {
    setCreateError(null);
    createMutation.mutate(values, {
      onSuccess: () => {
        reset();
        setShowForm(false);
        setCreateError(null);
      },
      onError: (err: unknown) => {
        const detail =
          (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
        setCreateError(
          typeof detail === "string"
            ? detail
            : "No se pudo crear la factura. Verificá los datos e intentá de nuevo."
        );
      },
    });
  }

  function handleMarcar(factura: Factura) {
    setMarcarTarget(factura);
  }

  function handleMarcarConfirmed() {
    if (marcarTarget) {
      marcarMutation.mutate(marcarTarget.id);
    }
    setMarcarTarget(null);
  }

  function handleDelete(factura: Factura) {
    setDeleteTarget(factura);
  }

  function handleDeleteConfirmed() {
    if (deleteTarget) {
      deleteMutation.mutate(deleteTarget.id);
    }
    setDeleteTarget(null);
  }

  return (
    <div className="max-w-5xl">
      <Link to="/liquidaciones" className="inline-flex items-center gap-1 text-sm text-blue-600 hover:underline mb-4">
        ← Volver a Liquidaciones
      </Link>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Facturas</h1>
        <button
          onClick={() => { setShowForm((v) => !v); setCreateError(null); }}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          {showForm ? "Cancelar" : "Nueva factura"}
        </button>
      </div>

      {/* Form */}
      {showForm && (
        <div className="border border-neutral-200 rounded-lg p-4 mb-6 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nueva factura</h2>
          <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="fact-usuario" className="block text-sm font-medium text-neutral-700 mb-1">
                Docente
              </label>
              <select
                id="fact-usuario"
                {...register("usuario_id")}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              >
                <option value="">Seleccioná un docente</option>
                {usuarios?.filter((u) => u.facturador).map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.apellidos}, {u.nombre}
                  </option>
                ))}
              </select>
              {errors.usuario_id && <p className="mt-1 text-xs text-red-600">{errors.usuario_id.message}</p>}
            </div>
            <div>
              <label htmlFor="fact-periodo" className="block text-sm font-medium text-neutral-700 mb-1">
                Período (AAAA-MM)
              </label>
              <input
                id="fact-periodo"
                {...register("periodo")}
                placeholder="2026-06"
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              />
              {errors.periodo && <p className="mt-1 text-xs text-red-600">{errors.periodo.message}</p>}
            </div>
            <div className="col-span-2">
              <label htmlFor="fact-detalle" className="block text-sm font-medium text-neutral-700 mb-1">
                Detalle
              </label>
              <input
                id="fact-detalle"
                {...register("detalle")}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              />
              {errors.detalle && <p className="mt-1 text-xs text-red-600">{errors.detalle.message}</p>}
            </div>
            <div>
              <label htmlFor="fact-monto" className="block text-sm font-medium text-neutral-700 mb-1">
                Monto (opcional)
              </label>
              <input
                id="fact-monto"
                type="number"
                step="0.01"
                {...register("monto", { valueAsNumber: true })}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
              >
                {createMutation.isPending ? "Guardando..." : "Guardar"}
              </button>
            </div>
            {createError && (
              <div className="col-span-2 px-3 py-2 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
                {createError}
              </div>
            )}
          </form>
        </div>
      )}

      {/* Filtros */}
      <div className="flex gap-4 mb-4">
        <select
          value={usuarioId}
          onChange={(e) => setUsuarioId(e.target.value)}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm w-56"
        >
          <option value="">Todos los docentes</option>
          {usuarios?.filter((u) => u.facturador).map((u) => (
            <option key={u.id} value={u.id}>
              {u.apellidos}, {u.nombre}
            </option>
          ))}
        </select>
        <input
          value={periodo}
          onChange={(e) => setPeriodo(e.target.value)}
          placeholder="Período AAAA-MM"
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm w-36"
        />
        <select
          value={estado}
          onChange={(e) => setEstado(e.target.value as "" | "pendiente" | "abonada")}
          className="border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        >
          <option value="">Todos los estados</option>
          <option value="pendiente">Pendiente</option>
          <option value="abonada">Abonada</option>
        </select>
      </div>

      {/* Tabla */}
      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando facturas...</p>
      )}

      {!isLoading && (!data || data.length === 0) && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay facturas con los filtros seleccionados.</p>
      )}

      {!isLoading && data && data.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
            <thead className="bg-neutral-50 text-neutral-600 text-left">
              <tr>
                <th className="px-4 py-3 font-medium">Docente</th>
                <th className="px-4 py-3 font-medium">Período</th>
                <th className="px-4 py-3 font-medium">Detalle</th>
                <th className="px-4 py-3 font-medium text-right">Monto</th>
                <th className="px-4 py-3 font-medium">Estado</th>
                <th className="px-4 py-3 font-medium">Abonada</th>
                <th className="px-4 py-3 font-medium"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {data.map((factura) => (
                <tr key={factura.id} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700">{factura.usuario_apellidos}, {factura.usuario_nombre}</td>
                  <td className="px-4 py-3">{factura.periodo}</td>
                  <td className="px-4 py-3 text-neutral-600 truncate max-w-xs">{factura.detalle}</td>
                  <td className="px-4 py-3 text-right">
                    {factura.monto != null
                      ? new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS" }).format(factura.monto)
                      : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                        factura.estado === "abonada"
                          ? "bg-green-100 text-green-700"
                          : "bg-orange-100 text-orange-700"
                      }`}
                    >
                      {factura.estado}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-neutral-400 text-xs">
                    {factura.abonada_at ? new Date(factura.abonada_at).toLocaleDateString("es-AR") : "—"}
                  </td>
                  <td className="px-4 py-3">
                    {factura.estado === "pendiente" && (
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleMarcar(factura)}
                          className="text-xs text-green-600 hover:underline"
                        >
                          Marcar abonada
                        </button>
                        <button
                          onClick={() => handleDelete(factura)}
                          className="text-xs text-red-600 hover:underline"
                        >
                          Eliminar
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <ConfirmModal
        isOpen={marcarTarget !== null}
        onClose={() => setMarcarTarget(null)}
        onConfirm={handleMarcarConfirmed}
        title={`¿Marcar como abonada?`}
        description={`La factura del período ${marcarTarget?.periodo ?? ""} será marcada como abonada.`}
        confirmLabel="Marcar abonada"
        isDestructive={false}
      />

      <ConfirmModal
        isOpen={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleDeleteConfirmed}
        title="¿Eliminar esta factura?"
        description="Esta acción no se puede deshacer. La factura será eliminada permanentemente."
        confirmLabel="Eliminar"
        isDestructive
      />
    </div>
  );
}
