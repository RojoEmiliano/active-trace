/**
 * features/comision/components/EstadoBadge.tsx
 *
 * Colorized badge for comunicacion estados.
 */
import type { EstadoComunicacion } from "../types";

interface Props {
  estado: EstadoComunicacion;
}

const CONFIG: Record<
  EstadoComunicacion,
  { label: string; className: string }
> = {
  Pendiente: {
    label: "Pendiente",
    className: "bg-yellow-100 text-yellow-800",
  },
  Enviando: {
    label: "Enviando",
    className: "bg-blue-100 text-blue-800",
  },
  Enviado: {
    label: "Enviado",
    className: "bg-green-100 text-green-800",
  },
  Fallido: {
    label: "Fallido",
    className: "bg-red-100 text-red-800",
  },
  Cancelado: {
    label: "Cancelado",
    className: "bg-neutral-100 text-neutral-600",
  },
};

export function EstadoBadge({ estado }: Props) {
  const { label, className } = CONFIG[estado];
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${className}`}
    >
      {label}
    </span>
  );
}
