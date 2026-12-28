import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { SIGUIENTES, tareaFormSchema, type TareaForm, type TareaResponse } from "../types";
import {
  useTareas,
  useCreateTarea,
  useUpdateEstadoTarea,
  useComentarios,
  useAddComentario,
} from "../hooks/useTareas";
import { useUsuariosAdmin } from "@/shared/hooks";
import { ErrorGuardado } from "@/shared/components/ErrorGuardado";

export function TareasPage() {
  const { data, isLoading } = useTareas();
  const createMutation = useCreateTarea();
  const updateEstadoMutation = useUpdateEstadoTarea();
  const { data: usuarios = [] } = useUsuariosAdmin();
  const personas = usuarios.map((u) => ({
    id: u.id,
    nombre: [u.apellidos, u.nombre].filter(Boolean).join(", ") || u.email,
  }));

  const [showCreate, setShowCreate] = useState(false);
  const [selectedTarea, setSelectedTarea] = useState<TareaResponse | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<TareaForm>({
    resolver: zodResolver(tareaFormSchema),
    defaultValues: { titulo: "", asignado_a: "" },
  });

  function onSubmit(values: TareaForm) {
    createMutation.mutate(
      {
        titulo: values.titulo,
        descripcion: values.descripcion,
        asignado_a: values.asignado_a,
        materia_id: values.materia_id,
      },
      {
        onSuccess: () => {
          reset();
          setShowCreate(false);
        },
      }
    );
  }

  const tareas = data?.items ?? [];

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Tareas</h1>
        <button
          onClick={() => setShowCreate((s) => !s)}
          className="px-3 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          Nueva tarea
        </button>
      </div>

      {showCreate && (
        <div className="border border-neutral-200 rounded-lg p-4 mb-6 bg-neutral-50">
          <h2 className="text-sm font-semibold text-neutral-700 mb-3">Crear tarea</h2>
          <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} className="space-y-3">
            <div>
              <label htmlFor="titulo" className="block text-xs font-medium text-neutral-600 mb-1">
                Título
              </label>
              <input
                id="titulo"
                {...register("titulo")}
                className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm"
              />
              {errors.titulo && (
                <p className="mt-1 text-xs text-red-600">{errors.titulo.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="asignado_a" className="block text-xs font-medium text-neutral-600 mb-1">
                Asignar a
              </label>
              <select
                id="asignado_a"
                {...register("asignado_a")}
                className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm"
              >
                <option value="">Seleccioná una persona</option>
                {personas.map((p) => (
                  <option key={p.id} value={p.id}>{p.nombre}</option>
                ))}
              </select>
              {errors.asignado_a && (
                <p className="mt-1 text-xs text-red-600">{errors.asignado_a.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="descripcion" className="block text-xs font-medium text-neutral-600 mb-1">
                Descripción <span className="font-normal text-neutral-400">(opcional)</span>
              </label>
              <textarea
                id="descripcion"
                rows={2}
                {...register("descripcion")}
                className="w-full border border-neutral-300 rounded px-3 py-1.5 text-sm resize-none"
              />
            </div>
            <ErrorGuardado errores={[createMutation.error]} />
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="px-3 py-1.5 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50"
              >
                {createMutation.isPending ? "Creando..." : "Crear"}
              </button>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="px-3 py-1.5 border border-neutral-300 rounded text-sm hover:bg-white"
              >
                Cancelar
              </button>
            </div>
          </form>
        </div>
      )}

      <ErrorGuardado errores={[updateEstadoMutation.error]} />

      {isLoading && (
        <p className="text-sm text-neutral-400 py-8 text-center">Cargando tareas...</p>
      )}

      {!isLoading && tareas.length === 0 && (
        <p className="text-sm text-neutral-400 py-8 text-center">No hay tareas creadas.</p>
      )}

      {!isLoading && tareas.length > 0 && (
        <div className="space-y-2">
          {tareas.map((tarea) => (
            <div
              key={tarea.id}
              className="border border-neutral-200 rounded-lg p-4"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <p className="font-medium text-sm text-neutral-800">{tarea.titulo}</p>
                  {tarea.descripcion && (
                    <p className="text-xs text-neutral-500 mt-1">{tarea.descripcion}</p>
                  )}
                  <p className="text-xs text-neutral-400 mt-1">
                    Asignado a: {personas.find((p) => p.id === tarea.asignado_a)?.nombre ?? "—"}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <select
                    value={tarea.estado}
                    onChange={(e) =>
                      updateEstadoMutation.mutate({ id: tarea.id, estado: e.target.value as TareaResponse["estado"] })
                    }
                    aria-label={`Estado de ${tarea.titulo}`}
                    disabled={SIGUIENTES[tarea.estado].length === 0}
                    className="border border-neutral-300 rounded px-2 py-1 text-xs disabled:opacity-60"
                  >
                    {[tarea.estado, ...SIGUIENTES[tarea.estado]].map((estado) => (
                      <option key={estado} value={estado}>{estado}</option>
                    ))}
                  </select>
                  <button
                    onClick={() =>
                      setSelectedTarea((t) => (t?.id === tarea.id ? null : tarea))
                    }
                    className="text-xs text-blue-600 hover:underline"
                  >
                    Comentarios
                  </button>
                </div>
              </div>
              {selectedTarea?.id === tarea.id && (
                <TareaComentarios tareaId={tarea.id} />
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function TareaComentarios({ tareaId }: { tareaId: string }) {
  const { data: comentariosData } = useComentarios(tareaId);
  const addComentario = useAddComentario(tareaId);
  const [texto, setTexto] = useState("");

  function submit() {
    if (!texto.trim()) return;
    addComentario.mutate(texto, { onSuccess: () => setTexto("") });
  }

  return (
    <div className="mt-3 pt-3 border-t border-neutral-100">
      <p className="text-xs font-medium text-neutral-600 mb-2">Comentarios</p>
      {comentariosData?.items && comentariosData.items.length > 0 ? (
        <ul className="space-y-1 mb-3">
          {comentariosData.items.map((c) => (
            <li key={c.id} className="text-xs text-neutral-600 bg-neutral-50 rounded px-2 py-1">
              {c.texto}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-neutral-400 mb-3">Sin comentarios.</p>
      )}
      <div className="flex gap-2">
        <input
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder="Agregar comentario..."
          className="flex-1 border border-neutral-300 rounded px-2 py-1 text-xs"
        />
        <button
          onClick={submit}
          disabled={addComentario.isPending}
          className="px-2 py-1 bg-blue-600 text-white rounded text-xs hover:bg-blue-700 disabled:opacity-50"
        >
          Enviar
        </button>
      </div>
    </div>
  );
}
