/**
 * features/comision/components/ActividadSelector.tsx
 *
 * Checkbox list for selecting which actividades to include in the analysis.
 */
import type { ActividadDetectada } from "../types";

interface Props {
  actividades: ActividadDetectada[];
  selected: string[];
  onChange: (selected: string[]) => void;
}

export function ActividadSelector({ actividades, selected, onChange }: Props) {
  function toggle(nombre: string) {
    if (selected.includes(nombre)) {
      onChange(selected.filter((n) => n !== nombre));
    } else {
      onChange([...selected, nombre]);
    }
  }

  function toggleAll() {
    if (selected.length === actividades.length) {
      onChange([]);
    } else {
      onChange(actividades.map((a) => a.nombre));
    }
  }

  const allSelected = actividades.length > 0 && selected.length === actividades.length;

  return (
    <div className="border border-neutral-200 rounded-lg overflow-hidden">
      <div className="bg-neutral-50 px-4 py-2 flex items-center gap-2 border-b border-neutral-200">
        <input
          type="checkbox"
          id="select-all"
          checked={allSelected}
          onChange={toggleAll}
          className="rounded"
        />
        <label htmlFor="select-all" className="text-sm font-medium text-neutral-700 cursor-pointer">
          Seleccionar todas ({actividades.length})
        </label>
      </div>
      <ul className="divide-y divide-neutral-100 max-h-64 overflow-y-auto">
        {actividades.map((actividad) => (
          <li key={actividad.nombre} className="px-4 py-2 flex items-center gap-2 hover:bg-neutral-50">
            <input
              type="checkbox"
              id={`act-${actividad.nombre}`}
              checked={selected.includes(actividad.nombre)}
              onChange={() => toggle(actividad.nombre)}
              className="rounded"
            />
            <label
              htmlFor={`act-${actividad.nombre}`}
              className="flex-1 text-sm text-neutral-700 cursor-pointer"
            >
              {actividad.nombre}
            </label>
            <span className="text-xs text-neutral-400 capitalize">
              {actividad.tipo}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
