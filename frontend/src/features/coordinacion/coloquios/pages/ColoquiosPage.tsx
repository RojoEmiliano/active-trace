import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { convocatoriaFormSchema, type ConvocatoriaForm, type ConvocatoriaOut } from "../types";
import {
  useMetricasColoquios,
  useConvocatorias,
  useCreateConvocatoria,
  useUpdateConvocatoria,
  useDeleteConvocatoria,
} from "../hooks/useColoquios";
import { useMaterias, useCohortes } from "@/shared/hooks";

type Mode = "list" | "create" | "edit";

export function ColoquiosPage() {
  const { data: metricas } = useMetricasColoquios();
  const { data: convocatorias, isLoading, isError, refetch } = useConvocatorias();
  const createMutation = useCreateConvocatoria();
  const updateMutation = useUpdateConvocatoria();
  const deleteMutation = useDeleteConvocatoria();
  const { data: materias = [] } = useMaterias();
  const { data: cohortes = [] } = useCohortes();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<ConvocatoriaOut | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ConvocatoriaForm>({
    resolver: zodResolver(convocatoriaFormSchema),
    defaultValues: {
      materia_id: "",
      cohorte_id: "",
      instancia: "",
      dias_disponibles: 0,
      fecha_inicio: "",
      cupos_por_dia: 0,
    },
  });

  function openCreate() {
    reset({
      materia_id: "",
      cohorte_id: "",
      instancia: "",
      dias_disponibles: 0,
      fecha_inicio: "",
      cupos_por_dia: 0,
    });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(c: ConvocatoriaOut) {
    reset({
      materia_id: c.materia_id,
      cohorte_id: c.cohorte_id,
      instancia: c.instancia,
      dias_disponibles: c.dias_disponibles,
      fecha_inicio: c.fecha_inicio,
      cupos_por_dia: c.cupos_por_dia,
    });
    setEditTarget(c);
    setMode("edit");
  }

  function onSubmit(values: ConvocatoriaForm) {
    const fechaIso = values.fecha_inicio.includes("T")
      ? values.fecha_inicio
      : `${values.fecha_inicio}T00:00:00`;
    if (mode === "create") {
      createMutation.mutate(
        {
          materia_id: values.materia_id,
          cohorte_id: values.cohorte_id,
          instancia: values.instancia,
          dias_disponibles: values.dias_disponibles,
          fecha_inicio: fechaIso,
          cupos_por_dia: values.cupos_por_dia,
        },
        { onSuccess: () => setMode("list") }
      );
    } else if (mode === "edit" && editTarget) {
      updateMutation.mutate(
        { id: editTarget.id, payload: { ...values, fecha_inicio: fechaIso } },
        { onSuccess: () => setMode("list") }
      );
    }
  }

  if (mode !== "list") {
    return (
      <div className="max-w-lg">
        <h1 className="text-xl font-bold text-neutral-800 mb-6">
          {mode === "create" ? "Nueva convocatoria" : "Editar convocatoria"}
        </h1>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            <label htmlFor="materia_id" className="block text-sm font-medium text-neutral-700 mb-1">
              Materia
            </label>
            <select
              id="materia_id"
              {...register("materia_id")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
            >
              <option value="">Seleccioná una materia</option>
              {materias.map((m) => (
                <option key={m.id} value={m.id}>{m.nombre}</option>
              ))}
            </select>
            {errors.materia_id && (
              <p className="mt-1 text-xs text-red-600">{errors.materia_id.message}</p>
            )}
          </div>
          <div>
            <label htmlFor="cohorte_id" className="block text-sm font-medium text-neutral-700 mb-1">
              Cohorte
            </label>
            <select
              id="cohorte_id"
              {...register("cohorte_id")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
            >
              <option value="">Seleccioná una cohorte</option>
              {cohortes.map((c) => (
                <option key={c.id} value={c.id}>{c.nombre}</option>
              ))}
            </select>
            {errors.cohorte_id && (
              <p className="mt-1 text-xs text-red-600">{errors.cohorte_id.message}</p>
            )}
          </div>
          <div>
            <label htmlFor="instancia" className="block text-sm font-medium text-neutral-700 mb-1">
              Instancia
            </label>
            <input
              id="instancia"
              type="text"
              {...register("instancia")}
              placeholder="p.ej. Final — 1er llamado"
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
            />
            {errors.instancia && (
              <p className="mt-1 text-xs text-red-600">{errors.instancia.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="fecha_inicio" className="block text-sm font-medium text-neutral-700 mb-1">
              Fecha de inicio
            </label>
            <input
              id="fecha_inicio"
              type="date"
              {...register("fecha_inicio")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
            />
            {errors.fecha_inicio && (
              <p className="mt-1 text-xs text-red-600">{errors.fecha_inicio.message}</p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="dias_disponibles" className="block text-sm font-medium text-neutral-700 mb-1">
                Días disponibles
              </label>
              <input
                id="dias_disponibles"
                type="number"
                step="1"
                {...register("dias_disponibles", { valueAsNumber: true })}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              />
              {errors.dias_disponibles && (
                <p className="mt-1 text-xs text-red-600">{errors.dias_disponibles.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="cupos_por_dia" className="block text-sm font-medium text-neutral-700 mb-1">
                Cupos por día
              </label>
              <input
                id="cupos_por_dia"
                type="number"
                step="1"
                {...register("cupos_por_dia", { valueAsNumber: true })}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              />
              {errors.cupos_por_dia && (
                <p className="mt-1 text-xs text-red-600">{errors.cupos_por_dia.message}</p>
              )}
            </div>
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="submit"
              disabled={createMutation.isPending || updateMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {createMutation.isPending || updateMutation.isPending ? "Guardando..." : "Guardar"}
            </button>
            <button
              type="button"
              onClick={() => setMode("list")}
              className="px-4 py-2 border border-neutral-300 rounded-lg text-sm hover:bg-neutral-50"
            >
              Cancelar
            </button>
          </div>
        </form>
      </div>
    );
  }

  return (
    <div className="max-w-5xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Coloquios</h1>
        <button
          onClick={openCreate}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          Nueva convocatoria
        </button>
      </div>

      {metricas && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
          {[
            { label: "Alumnos convocados", value: metricas.total_alumnos_convocados },
            { label: "Convocatorias activas", value: metricas.convocatorias_activas },
            { label: "Reservas activas", value: metricas.reservas_activas },
            { label: "Notas registradas", value: metricas.notas_registradas },
          ].map(({ label, value }) => (
            <div key={label} className="border border-neutral-200 rounded-lg p-3 text-center">
              <p className="text-2xl font-bold text-neutral-800">{value}</p>
              <p className="text-xs text-neutral-500 mt-0.5">{label}</p>
            </div>
          ))}
        </div>
      )}

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando convocatorias...</p>
      )}

      {isError && (
        <div className="text-center py-12">
          <p className="text-sm text-red-600 mb-3">
            Error al cargar las convocatorias.
          </p>
          <button
            onClick={() => void refetch()}
            className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-neutral-50"
          >
            Reintentar
          </button>
        </div>
      )}

      {!isLoading && !isError && (!convocatorias || convocatorias.length === 0) && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay convocatorias activas.</p>
      )}

      {!isLoading && !isError && convocatorias && convocatorias.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-neutral-200">
          <table className="w-full text-sm">
            <thead className="bg-neutral-50 text-neutral-600">
              <tr>
                <th className="px-4 py-3 text-left font-medium">Instancia</th>
                <th className="px-4 py-3 text-left font-medium">Materia / Cohorte</th>
                <th className="px-4 py-3 text-left font-medium">Inicio</th>
                <th className="px-4 py-3 text-left font-medium">Cupos libres</th>
                <th className="px-4 py-3 text-left font-medium">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {convocatorias.map((c) => (
                <tr key={c.id} className="hover:bg-neutral-50">
                  <td className="px-4 py-3 text-neutral-700 font-medium">{c.instancia}</td>
                  <td className="px-4 py-3 text-neutral-500">
                    {materias.find((m) => m.id === c.materia_id)?.nombre ?? c.materia_id.slice(0, 8)}
                    {" / "}
                    {cohortes.find((co) => co.id === c.cohorte_id)?.nombre ?? c.cohorte_id.slice(0, 8)}
                  </td>
                  <td className="px-4 py-3 text-neutral-500">{c.fecha_inicio}</td>
                  <td className="px-4 py-3">
                    <span className={`font-medium ${c.cupos_libres === 0 ? "text-red-600" : "text-green-700"}`}>
                      {c.cupos_libres}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <button
                        onClick={() => openEdit(c)}
                        className="text-xs text-blue-600 hover:underline"
                      >
                        Editar
                      </button>
                      <button
                        onClick={() => {
                          if (confirm("¿Eliminar esta convocatoria?")) {
                            deleteMutation.mutate(c.id);
                          }
                        }}
                        className="text-xs text-red-600 hover:underline"
                      >
                        Eliminar
                      </button>
                    </div>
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
