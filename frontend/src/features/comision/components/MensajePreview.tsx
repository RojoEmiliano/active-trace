/**
 * features/comision/components/MensajePreview.tsx
 *
 * Read-only preview of mensaje asunto + cuerpo.
 */
interface Props {
  asunto: string;
  cuerpo: string;
}

export function MensajePreview({ asunto, cuerpo }: Props) {
  return (
    <div className="border border-neutral-200 rounded-lg p-4 bg-neutral-50">
      <div className="mb-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
          Asunto
        </span>
        <p className="mt-1 text-sm text-neutral-800 font-medium">{asunto}</p>
      </div>
      <div>
        <span className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
          Cuerpo
        </span>
        <pre className="mt-1 text-sm text-neutral-700 whitespace-pre-wrap font-sans">
          {cuerpo}
        </pre>
      </div>
    </div>
  );
}
