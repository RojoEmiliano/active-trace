import { isAxiosError } from "axios";

/** Says why a save failed. Shows the API's own message when it wrote one for people. */
export function ErrorGuardado({ errores }: { errores: unknown[] }) {
  const error = errores.find(Boolean);
  if (!error) return null;
  const detail: unknown = isAxiosError<{ detail?: unknown }>(error)
    ? error.response?.data?.detail
    : undefined;
  return (
    <p role="alert" className="text-sm text-red-600">
      {typeof detail === "string"
        ? detail
        : "No se pudo guardar. Revisá los datos e intentá de nuevo."}
    </p>
  );
}
