/**
 * features/comision/components/FileUploadZone.tsx
 *
 * Drag-and-drop / click-to-select file upload zone.
 * Accepts xlsx and csv files only.
 */
import { useRef, useState, type DragEvent, type ChangeEvent } from "react";

interface Props {
  onFileSelected: (file: File) => void;
  disabled?: boolean;
  selectedFileName?: string | null;
}

const ACCEPTED = ".xlsx,.csv";

export function FileUploadZone({
  onFileSelected,
  disabled = false,
  selectedFileName = null,
}: Props) {
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    if (!disabled) setIsDragging(true);
  }

  function handleDragLeave() {
    setIsDragging(false);
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    const file = e.dataTransfer.files[0];
    if (file) onFileSelected(file);
  }

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) onFileSelected(file);
  }

  function handleClick() {
    if (!disabled) inputRef.current?.click();
  }

  const borderColor = isDragging
    ? "border-blue-500 bg-blue-50"
    : "border-neutral-300 bg-neutral-50 hover:bg-neutral-100";

  return (
    <div
      role="button"
      tabIndex={0}
      aria-label="Zona de carga de archivo"
      onClick={handleClick}
      onKeyDown={(e) => e.key === "Enter" && handleClick()}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${borderColor} ${
        disabled ? "opacity-50 cursor-not-allowed" : ""
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED}
        className="hidden"
        onChange={handleChange}
        disabled={disabled}
        data-testid="file-input"
      />
      {selectedFileName ? (
        <p className="text-sm text-neutral-700">
          <span className="font-medium">Archivo seleccionado:</span>{" "}
          {selectedFileName}
        </p>
      ) : (
        <>
          <p className="text-sm text-neutral-500">
            Arrastrá un archivo o hacé click para seleccionar
          </p>
          <p className="text-xs text-neutral-400 mt-1">
            Formatos aceptados: xlsx, csv
          </p>
        </>
      )}
    </div>
  );
}
