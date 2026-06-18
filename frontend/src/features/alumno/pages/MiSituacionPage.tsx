import { useMiSituacion } from "../hooks/useAlumno";
import type { MateriaAlumnoItem } from "../services/alumnoService";

function AtrasoStatus({ materia }: { materia: MateriaAlumnoItem }) {
  const { estado_atraso, umbral_pct, aprobadas, total } = materia;

  if (total === 0) {
    return <span className="text-xs text-neutral-400">Sin actividades</span>;
  }

  const pct = Math.round((aprobadas / total) * 100);
  const umbralLabel = umbral_pct !== null ? ` (umbral ${umbral_pct}%)` : "";

  if (estado_atraso === "al_dia") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-700">
        Al día · {aprobadas}/{total} ({pct}%){umbralLabel}
      </span>
    );
  }

  if (estado_atraso === "atrasado") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-700">
        Atrasado · {aprobadas}/{total} ({pct}%){umbralLabel}
      </span>
    );
  }

  // sin_datos — hay calificaciones pero no hay umbral configurado por el docente
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-neutral-100 text-neutral-500">
      {aprobadas}/{total} aprobadas ({pct}%)
    </span>
  );
}

function MateriaCard({ materia }: { materia: MateriaAlumnoItem }) {
  return (
    <div className="border border-neutral-200 rounded-lg overflow-hidden">
      <div className="bg-neutral-50 px-4 py-3 flex items-center gap-3 flex-wrap">
        <div>
          <span className="font-semibold text-sm text-neutral-800">{materia.materia_nombre}</span>
          <span className="ml-2 font-mono text-xs text-neutral-400">{materia.materia_codigo}</span>
        </div>
        <div className="ml-auto flex items-center gap-2">
          <span className="text-xs text-neutral-500">{materia.cohorte_nombre} · {materia.cohorte_anio}</span>
          <AtrasoStatus materia={materia} />
        </div>
      </div>
      {materia.calificaciones.length > 0 ? (
        <table className="w-full text-xs">
          <thead className="bg-neutral-50 border-t border-neutral-100 text-neutral-500">
            <tr>
              <th className="px-4 py-2 text-left font-medium">Actividad</th>
              <th className="px-4 py-2 text-right font-medium">Nota</th>
              <th className="px-4 py-2 text-center font-medium">Estado</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {materia.calificaciones.map((c, i) => (
              <tr key={i} className="hover:bg-neutral-50">
                <td className="px-4 py-2 text-neutral-700">{c.actividad}</td>
                <td className="px-4 py-2 text-right text-neutral-600">
                  {c.nota_numerica !== null ? c.nota_numerica : c.nota_textual ?? "—"}
                </td>
                <td className="px-4 py-2 text-center">
                  {c.aprobado ? (
                    <span className="text-green-600 font-medium">Aprobado</span>
                  ) : (
                    <span className="text-red-500">Pendiente</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="px-4 py-3 text-xs text-neutral-400 italic">Sin calificaciones registradas.</p>
      )}
    </div>
  );
}

export function MiSituacionPage() {
  const { data, isLoading, isError } = useMiSituacion();

  if (isLoading) {
    return <p className="text-sm text-neutral-400 py-8 text-center">Cargando...</p>;
  }

  if (isError) {
    return <p className="text-sm text-red-500 py-8 text-center">Error al cargar tu situación académica.</p>;
  }

  return (
    <div className="max-w-3xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-neutral-800">Mi Situación Académica</h1>
        <p className="text-sm text-neutral-500 mt-1">
          Tus calificaciones por materia, según los registros importados por tus docentes.
        </p>
      </div>

      {!data || data.materias.length === 0 ? (
        <div className="border border-neutral-200 rounded-lg px-6 py-10 text-center">
          <p className="text-neutral-500 text-sm">No tenés materias registradas en el sistema.</p>
          <p className="text-neutral-400 text-xs mt-1">Cuando tu docente importe el padrón, tus notas aparecerán aquí.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {data.materias.map((m) => (
            <MateriaCard key={`${m.materia_id}-${m.cohorte_id}`} materia={m} />
          ))}
        </div>
      )}
    </div>
  );
}
