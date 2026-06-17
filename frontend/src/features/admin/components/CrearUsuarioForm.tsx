import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

const nuevoUsuarioSchema = z.object({
  nombre: z.string().min(1, "Nombre requerido"),
  apellido: z.string().min(1, "Apellido requerido"),
  email: z.string().email("Email inválido"),
  password: z.string().min(8, "Mínimo 8 caracteres"),
  rol_id: z.string().optional(),
});

export type NuevoUsuarioForm = z.infer<typeof nuevoUsuarioSchema>;

interface CrearUsuarioFormProps {
  onSubmit: (values: NuevoUsuarioForm) => void;
  onCancel: () => void;
  isPending: boolean;
  error?: string | null;
}

export function CrearUsuarioForm({
  onSubmit,
  onCancel,
  isPending,
  error,
}: CrearUsuarioFormProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<NuevoUsuarioForm>({
    resolver: zodResolver(nuevoUsuarioSchema),
  });

  return (
    <form
      onSubmit={(e) => void handleSubmit(onSubmit)(e)}
      noValidate
      className="border border-neutral-200 rounded-lg p-4 mb-6 bg-neutral-50"
    >
      <h2 className="text-sm font-semibold text-neutral-700 mb-4">Nuevo usuario</h2>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label
            htmlFor="crear-nombre"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Nombre
          </label>
          <input
            id="crear-nombre"
            {...register("nombre")}
            aria-label="Nombre"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
          {errors.nombre && (
            <p className="mt-1 text-xs text-red-600">{errors.nombre.message}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="crear-apellido"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Apellido
          </label>
          <input
            id="crear-apellido"
            {...register("apellido")}
            aria-label="Apellido"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
          {errors.apellido && (
            <p className="mt-1 text-xs text-red-600">{errors.apellido.message}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="crear-email"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Email *
          </label>
          <input
            id="crear-email"
            type="email"
            {...register("email")}
            aria-label="Email"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
          {errors.email && (
            <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="crear-password"
            className="block text-sm font-medium text-neutral-700 mb-1"
          >
            Contraseña *
          </label>
          <input
            id="crear-password"
            type="password"
            {...register("password")}
            aria-label="Contraseña"
            className="w-full border border-neutral-300 rounded-lg px-3 py-2 text-sm"
          />
          {errors.password && (
            <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
          )}
        </div>
      </div>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <div className="mt-4 flex gap-3">
        <button
          type="submit"
          disabled={isPending}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
        >
          {isPending ? "Creando..." : "Crear usuario"}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="px-4 py-2 border border-neutral-300 rounded-lg text-sm font-medium hover:bg-neutral-50"
        >
          Cancelar
        </button>
      </div>
    </form>
  );
}
