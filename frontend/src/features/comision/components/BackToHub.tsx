import { Link } from "react-router-dom";

export function BackToHub() {
  return (
    <Link
      to="/comision"
      className="inline-flex items-center gap-1 text-sm text-neutral-500 hover:text-neutral-700 mb-4"
    >
      ← Mis Comisiones
    </Link>
  );
}
