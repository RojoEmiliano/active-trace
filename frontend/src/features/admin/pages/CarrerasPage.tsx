import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { carreraFormSchema, type CarreraForm, type Carrera } from "../types";
import { useCarreras, useCreateCarrera, useUpdateCarrera } from "../hooks/useAdmin";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";
import { MateriasDeCarrera } from "../components/MateriasDeCarrera";

type Mode = "list" | "create" | "edit" | "detail";

export function CarrerasPage() {
  const { data, isLoading } = useCarreras();
  const createMutation = useCreateCarrera();
  const updateMutation = useUpdateCarrera();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<Carrera | null>(null);
  const [detailTarget, setDetailTarget] = useState<Carrera | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CarreraForm>({
    resolver: zodResolver(carreraFormSchema),
    defaultValues: { codigo: "", nombre: "", estado: "Activa" },
  });

  function openCreate() {
    createMutation.reset();
    updateMutation.reset();
    reset({ codigo: "", nombre: "", estado: "Activa" });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(carrera: Carrera) {
    createMutation.reset();
    updateMutation.reset();
    reset({ codigo: carrera.codigo, nombre: carrera.nombre, estado: carrera.estado });
    setEditTarget(carrera);
    setMode("edit");
  }

  function openDetail(carrera: Carrera) {
    setDetailTarget(carrera);
    setMode("detail");
  }

  function toggleEstado(carrera: Carrera) {
    const nuevoEstado = carrera.estado === "Activa" ? "Inactiva" : "Activa";
    updateMutation.mutate({ id: carrera.id, payload: { estado: nuevoEstado } });
  }

  function onSubmit(values: CarreraForm) {
    if (mode === "create") {
      const { codigo, nombre } = values;
      createMutation.mutate({ codigo, nombre }, { onSuccess: () => setMode("list") });
    } else if (mode === "edit" && editTarget) {
      updateMutation.mutate({ id: editTarget.id, payload: values }, { onSuccess: () => setMode("list") });
    }
  }

  if (mode === "detail" && detailTarget) {
    return (
      <div className="max-w-3xl">
        <button
          onClick={() => setMode("list")}
          className="inline-flex items-center gap-1 text-sm text-blue-600 hover:underline mb-4"
        >
          ← Volver a Carreras
        </button>
        <div className="flex items-center gap-3 mb-6">
          <h1 className="text-xl font-bold text-neutral-800">
            Materias — {detailTarget.nombre}
          </h1>
          <span className="font-mono text-xs bg-neutral-100 text-neutral-500 px-2 py-0.5 rounded">
            {detailTarget.codigo}
          </span>
        </div>
        <p className="text-sm text-neutral-500 mb-4">
          Materias con docentes asignados en cada cohorte de esta carrera.
        </p>
        <MateriasDeCarrera carrera={detailTarget} />
      </div>
    );
  }

  if (mode !== "list") {
    return (
      <div className="max-w-md">
        <h1 className="text-xl font-bold text-neutral-800 mb-6">
          {mode === "create" ? "Nueva carrera" : "Editar carrera"}
        </h1>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            <label htmlFor="car-codigo" className="block text-sm font-medium text-neutral-700 mb-1">Código</label>
            <input id="car-codigo" {...register("codigo")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.codigo && <p className="mt-1 text-xs text-red-600">{errors.codigo.message}</p>}
          </div>
          <div>
            <label htmlFor="car-nombre" className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
            <input id="car-nombre" {...register("nombre")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.nombre && <p className="mt-1 text-xs text-red-600">{errors.nombre.message}</p>}
          </div>
          {mode === "edit" && (
            <div>
              <label htmlFor="car-estado" className="block text-sm font-medium text-neutral-700 mb-1">Estado</label>
              <select id="car-estado" {...register("estado")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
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
    <div className="max-w-3xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Carreras</h1>
        <button onClick={openCreate} className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          Nueva carrera
        </button>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando carreras...</p>}
      {!isLoading && (!data || data.length === 0) && <p className="text-sm text-neutral-400 py-8 text-center">No hay carreras registradas.</p>}

      {!isLoading && data && data.length > 0 && (
        <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
          <thead className="bg-neutral-50 text-neutral-600 text-left">
            <tr>
              <th className="px-4 py-3 font-medium">Código</th>
              <th className="px-4 py-3 font-medium">Nombre</th>
              <th className="px-4 py-3 font-medium">Estado</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {data.map((carrera) => (
              <tr key={carrera.id} className="hover:bg-neutral-50">
                <td className="px-4 py-3 font-mono text-xs">{carrera.codigo}</td>
                <td className="px-4 py-3 font-medium">{carrera.nombre}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${carrera.estado === "Activa" ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"}`}>
                    {carrera.estado}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <div className="flex gap-3">
                    <button onClick={() => openEdit(carrera)} className="text-xs text-blue-600 hover:underline">Editar</button>
                    <button onClick={() => toggleEstado(carrera)} className="text-xs text-neutral-500 hover:underline">
                      {carrera.estado === "Activa" ? "Desactivar" : "Activar"}
                    </button>
                    <button onClick={() => openDetail(carrera)} className="text-xs text-violet-600 hover:underline">Materias</button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
