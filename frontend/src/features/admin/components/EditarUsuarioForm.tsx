import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

const editUsuarioSchema = z.object({
  nombre: z.string().min(1, "Nombre requerido"),
  apellido: z.string().min(1, "Apellido requerido"),
  email: z.string().email("Email inválido"),
});

export type EditUsuarioForm = z.infer<typeof editUsuarioSchema>;

interface EditarUsuarioFormProps {
  usuario: EditUsuarioForm;
  onSubmit: (values: EditUsuarioForm) => void;
  onCancel: () => void;
  isPending: boolean;
  error?: string | null;
}

export function EditarUsuarioForm({
  usuario,
  onSubmit,
  onCancel,
  isPending,
  error,
}: EditarUsuarioFormProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<EditUsuarioForm>({
    resolver: zodResolver(editUsuarioSchema),
    defaultValues: usuario,
  });

  return (
    <form
      onSubmit={(e) => void handleSubmit(onSubmit)(e)}
      noValidate
      className="border border-blue-200 rounded-lg p-4 mb-6 bg-blue-50"
    >
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold text-neutral-700">Editar usuario</h2>
        <button
          type="button"
          onClick={onCancel}
          className="text-xs text-neutral-500 hover:underline"
        >
          Cancelar
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label
            htmlFor="edit-nombre"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Nombre
          </label>
          <input
            id="edit-nombre"
            {...register("nombre")}
            aria-label="Nombre"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white"
          />
          {errors.nombre && (
            <p className="mt-1 text-xs text-red-600">{errors.nombre.message}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="edit-apellido"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Apellido
          </label>
          <input
            id="edit-apellido"
            {...register("apellido")}
            aria-label="Apellido"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white"
          />
          {errors.apellido && (
            <p className="mt-1 text-xs text-red-600">{errors.apellido.message}</p>
          )}
        </div>

        <div className="col-span-2">
          <label
            htmlFor="edit-email"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Email
          </label>
          <input
            id="edit-email"
            type="email"
            {...register("email")}
            aria-label="Email"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm bg-white"
          />
          {errors.email && (
            <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>
          )}
        </div>
      </div>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <div className="mt-4">
        <button
          type="submit"
          disabled={isPending}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
        >
          {isPending ? "Guardando..." : "Guardar cambios"}
        </button>
      </div>
    </form>
  );
}
