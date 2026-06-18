/**
 * features/comision/components/AlumnoTable.tsx
 *
 * Tabla de alumnos atrasados con selección por checkbox.
 */
import type { AlumnoAtrasado } from "../types";

interface Props {
  alumnos: AlumnoAtrasado[];
  selectedIds: string[];
  onSelectionChange: (ids: string[]) => void;
  selectable?: boolean;
}

export function AlumnoTable({ alumnos, selectedIds, onSelectionChange, selectable = true }: Props) {
  function toggleRow(id: string) {
    if (selectedIds.includes(id)) {
      onSelectionChange(selectedIds.filter((x) => x !== id));
    } else {
      onSelectionChange([...selectedIds, id]);
    }
  }

  function toggleAll() {
    if (selectedIds.length === alumnos.length) {
      onSelectionChange([]);
    } else {
      onSelectionChange(alumnos.map((a) => a.entrada_padron_id));
    }
  }

  const allSelected =
    alumnos.length > 0 && selectedIds.length === alumnos.length;

  if (alumnos.length === 0) {
    return (
      <div className="text-center py-12 text-neutral-400 text-sm">
        No hay alumnos atrasados
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-sm">
        <thead>
          <tr className="border-b border-neutral-200 bg-neutral-50">
            {selectable && (
              <th className="px-3 py-2 text-left">
                <input
                  type="checkbox"
                  checked={allSelected}
                  onChange={toggleAll}
                  aria-label="Seleccionar todos"
                />
              </th>
            )}
            <th className="px-3 py-2 text-left font-medium text-neutral-700">
              Alumno
            </th>
            <th className="px-3 py-2 text-left font-medium text-neutral-700">
              Motivo
            </th>
            <th className="px-3 py-2 text-right font-medium text-neutral-700">
              Faltantes
            </th>
            <th className="px-3 py-2 text-right font-medium text-neutral-700">
              Insuficientes
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-100">
          {alumnos.map((alumno) => (
            <tr
              key={alumno.entrada_padron_id}
              className={selectable ? "hover:bg-neutral-50 cursor-pointer" : "hover:bg-neutral-50"}
              onClick={selectable ? () => toggleRow(alumno.entrada_padron_id) : undefined}
            >
              {selectable && (
                <td className="px-3 py-2">
                  <input
                    type="checkbox"
                    checked={selectedIds.includes(alumno.entrada_padron_id)}
                    onChange={() => toggleRow(alumno.entrada_padron_id)}
                    onClick={(e) => e.stopPropagation()}
                    aria-label={`Seleccionar ${alumno.nombre}`}
                  />
                </td>
              )}
              <td className="px-3 py-2 font-medium text-neutral-800">
                {alumno.apellidos}, {alumno.nombre}
              </td>
              <td className="px-3 py-2 text-neutral-500">
                {alumno.motivo.replace(/_/g, " ")}
              </td>
              <td className="px-3 py-2 text-right">
                <span className="font-semibold text-red-600">
                  {alumno.actividades_faltantes.length}
                </span>
              </td>
              <td className="px-3 py-2 text-right">
                <span className="font-semibold text-orange-500">
                  {alumno.actividades_insuficientes.length}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
