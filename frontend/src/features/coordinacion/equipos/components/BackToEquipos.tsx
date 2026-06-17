import { Link } from "react-router-dom";

export function BackToEquipos() {
  return (
    <Link
      to="/coordinacion/equipos"
      className="inline-flex items-center gap-1 text-sm text-neutral-500 hover:text-neutral-700 mb-4"
    >
      ← Gestión de equipos
    </Link>
  );
}
