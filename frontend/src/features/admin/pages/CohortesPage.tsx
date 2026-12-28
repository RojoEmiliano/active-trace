import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { cohorteFormSchema, type CohorteForm, type Cohorte } from "../types";
import { useCohortes, useCreateCohorte, useUpdateCohorte, useCarreras } from "../hooks/useAdmin";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";

type Mode = "list" | "create" | "edit";

export function CohortesPage() {
  const [filtroCarreraId, setFiltroCarreraId] = useState("");

  const { data: carreras } = useCarreras();
  const { data, isLoading } = useCohortes(filtroCarreraId || undefined);
  const createMutation = useCreateCohorte();
  const updateMutation = useUpdateCohorte();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<Cohorte | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CohorteForm>({
    resolver: zodResolver(cohorteFormSchema),
    defaultValues: { carrera_id: "", nombre: "", anio: new Date().getFullYear(), vig_desde: "", estado: "Activa" },
  });

  function openCreate() {
    createMutation.reset();
    updateMutation.reset();
    reset({ carrera_id: "", nombre: "", anio: new Date().getFullYear(), vig_desde: "", estado: "Activa" });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(cohorte: Cohorte) {
    createMutation.reset();
    updateMutation.reset();
    reset({
      carrera_id: cohorte.carrera_id,
      nombre: cohorte.nombre,
      anio: cohorte.anio,
      vig_desde: cohorte.vig_desde,
      vig_hasta: cohorte.vig_hasta ?? undefined,
      estado: cohorte.estado,
    });
    setEditTarget(cohorte);
    setMode("edit");
  }

  function onSubmit(values: CohorteForm) {
    if (mode === "create") {
      const { carrera_id, nombre, anio, vig_desde, vig_hasta } = values;
      createMutation.mutate(
        { carrera_id, nombre, anio, vig_desde, vig_hasta },
        { onSuccess: () => setMode("list") }
      );
    } else if (mode === "edit" && editTarget) {
      const { nombre, anio, vig_desde, vig_hasta, estado } = values;
      updateMutation.mutate(
        { id: editTarget.id, payload: { nombre, anio, vig_desde, vig_hasta: vig_hasta ?? "", estado } },
        { onSuccess: () => setMode("list") }
      );
    }
  }

  if (mode !== "list") {
    return (
      <div className="max-w-md">
        <h1 className="text-xl font-bold text-neutral-800 mb-6">
          {mode === "create" ? "Nueva cohorte" : "Editar cohorte"}
        </h1>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            {mode === "edit" ? (
              <>
                <span className="block text-sm font-medium text-neutral-700 mb-1">Carrera</span>
                <p className="px-3 py-2 text-sm rounded-lg bg-neutral-100 text-neutral-600">
                  {carreras?.find((c) => c.id === editTarget?.carrera_id)?.nombre ?? "—"}
                </p>
              </>
            ) : (
              <>
                <label htmlFor="coh-carrera" className="block text-sm font-medium text-neutral-700 mb-1">Carrera</label>
                <select id="coh-carrera" {...register("carrera_id")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                  <option value="">Seleccioná una carrera</option>
                  {carreras?.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                </select>
              </>
            )}
            {errors.carrera_id && <p className="mt-1 text-xs text-red-600">{errors.carrera_id.message}</p>}
          </div>
          <div>
            <label htmlFor="coh-nombre" className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
            <input id="coh-nombre" {...register("nombre")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.nombre && <p className="mt-1 text-xs text-red-600">{errors.nombre.message}</p>}
          </div>
          <div>
            <label htmlFor="coh-anio" className="block text-sm font-medium text-neutral-700 mb-1">Año</label>
            <input id="coh-anio" type="number" {...register("anio", { valueAsNumber: true })} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.anio && <p className="mt-1 text-xs text-red-600">{errors.anio.message}</p>}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="coh-desde" className="block text-sm font-medium text-neutral-700 mb-1">Vigencia desde</label>
              <input id="coh-desde" type="date" {...register("vig_desde")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
              {errors.vig_desde && <p className="mt-1 text-xs text-red-600">{errors.vig_desde.message}</p>}
            </div>
            <div>
              <label htmlFor="coh-hasta" className="block text-sm font-medium text-neutral-700 mb-1">Vigencia hasta (opcional)</label>
              <input id="coh-hasta" type="date" {...register("vig_hasta")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            </div>
          </div>
          {mode === "edit" && (
            <div>
              <label htmlFor="coh-estado" className="block text-sm font-medium text-neutral-700 mb-1">Estado</label>
              <select id="coh-estado" {...register("estado")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="Activa">Activa</option>
                <option value="Inactiva">Inactiva</option>
              </select>
            </div>
          )}
          <ErrorGuardado errores={[createMutation.error, updateMutation.error]} />
          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={createMutation.isPending || updateMutation.isPending} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending || updateMutation.isPending ? "Guardando..." : "Guardar"}
            </button>
            <button type="button" onClick={() => setMode("list")} className="px-4 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50">
              Cancelar
            </button>
          </div>
        </form>
      </div>
    );
  }

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Cohortes</h1>
        <button onClick={openCreate} className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          Nueva cohorte
        </button>
      </div>

      <div className="mb-4 w-72">
        <select
          value={filtroCarreraId}
          onChange={(e) => setFiltroCarreraId(e.target.value)}
          className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
        >
          <option value="">Todas las carreras</option>
          {carreras?.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
        </select>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando cohortes...</p>}
      {!isLoading && (!data || data.length === 0) && <p className="text-sm text-neutral-400 py-8 text-center">No hay cohortes registradas.</p>}

      {!isLoading && data && data.length > 0 && (
        <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
          <thead className="bg-neutral-50 text-neutral-600 text-left">
            <tr>
              <th className="px-4 py-3 font-medium">Nombre</th>
              <th className="px-4 py-3 font-medium">Año</th>
              <th className="px-4 py-3 font-medium">Vigencia desde</th>
              <th className="px-4 py-3 font-medium">Estado</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {data.map((cohorte) => (
              <tr key={cohorte.id} className="hover:bg-neutral-50">
                <td className="px-4 py-3 font-medium">{cohorte.nombre}</td>
                <td className="px-4 py-3">{cohorte.anio}</td>
                <td className="px-4 py-3">{cohorte.vig_desde}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${cohorte.estado === "Activa" ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"}`}>
                    {cohorte.estado}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <button onClick={() => openEdit(cohorte)} className="text-xs text-blue-600 hover:underline">Editar</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
