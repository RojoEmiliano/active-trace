import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { avisoFormSchema, type AvisoForm, type AvisoResponse } from "../types";
import { useAvisos, useCreateAviso, useUpdateAviso, useDeleteAviso } from "../hooks/useAvisos";

type Mode = "list" | "create" | "edit";

export function AvisosPage() {
  const { data, isLoading } = useAvisos();
  const createMutation = useCreateAviso();
  const updateMutation = useUpdateAviso();
  const deleteMutation = useDeleteAviso();

  const [mode, setMode] = useState<Mode>("list");
  const [editTarget, setEditTarget] = useState<AvisoResponse | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<AvisoForm>({
    resolver: zodResolver(avisoFormSchema),
    defaultValues: {
      titulo: "",
      cuerpo: "",
      alcance: "global",
      severidad: "info",
      requiere_ack: false,
      orden: 0,
      inicio_en: "",
    },
  });

  function openCreate() {
    reset({
      titulo: "",
      cuerpo: "",
      alcance: "global",
      severidad: "info",
      requiere_ack: false,
      orden: 0,
      inicio_en: "",
    });
    setEditTarget(null);
    setMode("create");
  }

  function openEdit(aviso: AvisoResponse) {
    reset({
      titulo: aviso.titulo,
      cuerpo: aviso.cuerpo,
      alcance: aviso.alcance,
      severidad: aviso.severidad,
      requiere_ack: aviso.requiere_ack,
      orden: aviso.orden,
      inicio_en: aviso.inicio_en,
      fin_en: aviso.fin_en ?? undefined,
    });
    setEditTarget(aviso);
    setMode("edit");
  }

  function onSubmit(values: AvisoForm) {
    if (mode === "create") {
      createMutation.mutate(values, { onSuccess: () => setMode("list") });
    } else if (mode === "edit" && editTarget) {
      updateMutation.mutate(
        { id: editTarget.id, payload: values },
        { onSuccess: () => setMode("list") }
      );
    }
  }

  function handleDelete(id: string) {
    if (confirm("¿Eliminar este aviso?")) {
      deleteMutation.mutate(id);
    }
  }

  if (mode !== "list") {
    return (
      <div className="max-w-lg">
        <h1 className="text-xl font-bold text-neutral-800 mb-6">
          {mode === "create" ? "Nuevo aviso" : "Editar aviso"}
        </h1>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-4">
          <div>
            <label htmlFor="titulo" className="block text-sm font-medium text-neutral-700 mb-1">
              Título
            </label>
            <input
              id="titulo"
              {...register("titulo")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
            />
            {errors.titulo && (
              <p className="mt-1 text-xs text-red-600">{errors.titulo.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="cuerpo" className="block text-sm font-medium text-neutral-700 mb-1">
              Cuerpo
            </label>
            <textarea
              id="cuerpo"
              rows={4}
              {...register("cuerpo")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm resize-none"
            />
            {errors.cuerpo && (
              <p className="mt-1 text-xs text-red-600">{errors.cuerpo.message}</p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="alcance" className="block text-sm font-medium text-neutral-700 mb-1">
                Alcance
              </label>
              <select
                id="alcance"
                {...register("alcance")}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              >
                <option value="global">Global</option>
                <option value="por_materia">Por materia</option>
                <option value="por_cohorte">Por cohorte</option>
                <option value="por_rol">Por rol</option>
              </select>
            </div>
            <div>
              <label htmlFor="severidad" className="block text-sm font-medium text-neutral-700 mb-1">
                Severidad
              </label>
              <select
                id="severidad"
                {...register("severidad")}
                className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
              >
                <option value="info">Info</option>
                <option value="advertencia">Advertencia</option>
                <option value="urgente">Urgente</option>
                <option value="critico">Crítico</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="inicio_en" className="block text-sm font-medium text-neutral-700 mb-1">
              Inicio
            </label>
            <input
              id="inicio_en"
              type="datetime-local"
              {...register("inicio_en")}
              className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
            />
            {errors.inicio_en && (
              <p className="mt-1 text-xs text-red-600">{errors.inicio_en.message}</p>
            )}
          </div>

          <div className="flex items-center gap-2">
            <input id="requiere_ack" type="checkbox" {...register("requiere_ack")} />
            <label htmlFor="requiere_ack" className="text-sm text-neutral-700">
              Requiere confirmación (ACK)
            </label>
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
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Avisos</h1>
        <button
          onClick={openCreate}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          Nuevo aviso
        </button>
      </div>

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando avisos...</p>
      )}

      {!isLoading && (!data || data.length === 0) && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay avisos publicados.</p>
      )}

      {!isLoading && data && data.length > 0 && (
        <ul className="space-y-3">
          {data.map((aviso) => (
            <li
              key={aviso.id}
              className="border border-neutral-200 rounded-lg p-4 hover:bg-neutral-50"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="font-medium text-neutral-800 text-sm">{aviso.titulo}</p>
                  <p className="text-xs text-neutral-500 mt-1 line-clamp-2">{aviso.cuerpo}</p>
                  <div className="flex gap-2 mt-2">
                    <span className="px-1.5 py-0.5 bg-neutral-100 rounded text-xs text-neutral-600">
                      {aviso.alcance}
                    </span>
                    <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${
                      aviso.severidad === "critico"
                        ? "bg-red-100 text-red-700"
                        : aviso.severidad === "urgente"
                        ? "bg-orange-100 text-orange-700"
                        : aviso.severidad === "advertencia"
                        ? "bg-yellow-100 text-yellow-700"
                        : "bg-blue-100 text-blue-700"
                    }`}>
                      {aviso.severidad}
                    </span>
                  </div>
                </div>
                <div className="flex gap-2 shrink-0">
                  <button
                    onClick={() => openEdit(aviso)}
                    className="text-xs text-blue-600 hover:underline"
                  >
                    Editar
                  </button>
                  <button
                    onClick={() => handleDelete(aviso.id)}
                    className="text-xs text-red-600 hover:underline"
                  >
                    Eliminar
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
