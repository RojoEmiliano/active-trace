/**
 * shared/components/ForbiddenPage.tsx — 403 Forbidden page.
 */
import { Link } from "react-router-dom";

export function ForbiddenPage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-neutral-50">
      <div className="text-center max-w-md px-4">
        <h1 className="text-6xl font-bold text-brand-500 mb-4">403</h1>
        <h2 className="text-2xl font-semibold text-neutral-800 mb-2">
          Acceso denegado
        </h2>
        <p className="text-neutral-500 mb-6">
          No tenés los permisos necesarios para acceder a este recurso.
        </p>
        <Link
          to="/"
          className="inline-block px-4 py-2 bg-brand-500 text-white rounded-md hover:bg-brand-600 transition-colors text-sm font-medium"
        >
          Volver al inicio
        </Link>
      </div>
    </div>
  );
}
