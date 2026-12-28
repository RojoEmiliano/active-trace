import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { materiaFormSchema, type MateriaForm, type Materia } from "../types";
import { useMaterias, useCreateMateria, useUpdateMateria } from "../hooks/useAdmin";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";

type Mode = "list" | "create" | "edit";

export function MateriasPage() {
  const { data, isLoading } = useMaterias();
  const createMutation = useCreateMateria();
  const updateMutation = useUpdateMateria();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<Materia | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<MateriaForm>({
    resolver: zodResolver(materiaFormSchema),
    defaultValues: { codigo: "", nombre: "", estado: "activa" },
  });

  function openCreate() {
    createMutation.reset();
    updateMutation.reset();
    reset({ codigo: "", nombre: "", estado: "activa" });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(materia: Materia) {
    createMutation.reset();
    updateMutation.reset();
    reset({ codigo: materia.codigo, nombre: materia.nombre, estado: materia.estado });
    setEditTarget(materia);
    setMode("edit");
  }

  function toggleEstado(materia: Materia) {
    const nuevoEstado = materia.estado === "activa" ? "inactiva" : "activa";
    updateMutation.mutate({ id: materia.id, payload: { estado: nuevoEstado } });
  }

  function onSubmit(values: MateriaForm) {
    if (mode === "create") {
      const { codigo, nombre } = values;
      createMutation.mutate({ codigo, nombre }, { onSuccess: () => setMode("list") });
    } else if (mode === "edit" && editTarget) {
      updateMutation.mutate({ id: editTarget.id, payload: values }, { onSuccess: () => setMode("list") });
    }
  }

  if (mode !== "list") {
    return (
      <div className="max-w-md">
        <h1 className="text-xl font-bold text-neutral-800 mb-6">
          {mode === "create" ? "Nueva materia" : "Editar materia"}
        </h1>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            <label htmlFor="mat-codigo" className="block text-sm font-medium text-neutral-700 mb-1">Código</label>
            <input id="mat-codigo" {...register("codigo")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.codigo && <p className="mt-1 text-xs text-red-600">{errors.codigo.message}</p>}
          </div>
          <div>
            <label htmlFor="mat-nombre" className="block text-sm font-medium text-neutral-700 mb-1">Nombre</label>
            <input id="mat-nombre" {...register("nombre")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm" />
            {errors.nombre && <p className="mt-1 text-xs text-red-600">{errors.nombre.message}</p>}
          </div>
          {mode === "edit" && (
            <div>
              <label htmlFor="mat-estado" className="block text-sm font-medium text-neutral-700 mb-1">Estado</label>
              <select id="mat-estado" {...register("estado")} className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm">
                <option value="activa">Activa</option>
                <option value="inactiva">Inactiva</option>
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
        <h1 className="text-xl font-bold text-neutral-800">Materias</h1>
        <button onClick={openCreate} className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700">
          Nueva materia
        </button>
      </div>

      {isLoading && <p className="text-sm text-neutral-400 py-8 text-center">Cargando materias...</p>}
      {!isLoading && (!data || data.length === 0) && <p className="text-sm text-neutral-400 py-8 text-center">No hay materias registradas.</p>}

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
            {data.map((materia) => (
              <tr key={materia.id} className="hover:bg-neutral-50">
                <td className="px-4 py-3 font-mono text-xs">{materia.codigo}</td>
                <td className="px-4 py-3 font-medium">{materia.nombre}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${materia.estado === "activa" ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"}`}>
                    {materia.estado}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <div className="flex gap-3">
                    <button onClick={() => openEdit(materia)} className="text-xs text-blue-600 hover:underline">Editar</button>
                    <button onClick={() => toggleEstado(materia)} className="text-xs text-neutral-500 hover:underline">
                      {materia.estado === "activa" ? "Desactivar" : "Activar"}
                    </button>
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
