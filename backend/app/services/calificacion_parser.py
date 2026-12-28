"""
app/services/calificacion_parser.py — Parser de archivos de calificaciones LMS (C-10).

Función principal:
    parse_calificacion_file(file_bytes, filename)
        -> tuple[list[dict], list[dict], list[str]]
           (actividades_detectadas, filas_parseadas, warnings)

Actividad detectada: {"nombre": str, "tipo": "numerica" | "textual"}
Fila parseada: {"email": str, "nombre": str, "apellidos": str, <actividad>: valor, ...}

Columnas metadato (ignoradas como actividades):
    nombre, apellido, apellidos, email, id, dni, legajo, comision, grupo,
    usuario, user, matrícula, matricula, student_id, fullname, firstname, lastname

Columnas actividad: todo lo que NO sea metadato.
Tipo de nota por columna: numérica si todos los valores no-vacíos son float; textual si no.
"""
from __future__ import annotations

import csv
import io

_MAX_ROWS = 5000

_EMAIL_COLS: frozenset[str] = frozenset({
    "email", "correo", "dirección_de_correo", "dirección_email", "email_address",
})

_METADATA_COLS: frozenset[str] = frozenset({
    "nombre", "apellido", "apellidos", "email", "correo", "id", "dni",
    "legajo", "comision", "comisión", "grupo", "usuario", "user",
    "matrícula", "matricula", "student_id", "fullname", "firstname",
    "lastname", "first_name", "last_name", "identificador",
    # Encabezados con los que exporta Moodle
    "apellido(s)", "nombre_completo", "número_de_id", "institución", "departamento",
    "dirección_de_correo", "dirección_email", "email_address",
    "última_descarga_de_este_curso",
})


def parse_calificacion_file(
    file_bytes: bytes,
    filename: str,
) -> tuple[list[dict], list[dict], list[str]]:
    """Parsea archivo de calificaciones LMS (xlsx o csv).

    Returns:
        (actividades, filas, warnings)
          - actividades: list[{"nombre": str, "tipo": "numerica"|"textual"}]
          - filas: list[dict] — una por alumno, con email + valores de actividades
          - warnings: list[str] — filas problemáticas (email vacío, etc.)

    Raises:
        ValueError: extensión no soportada, >5000 filas, o sin columnas de actividad
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "xlsx":
        headers, data_rows = _read_xlsx(file_bytes)
    elif ext == "csv":
        headers, data_rows = _read_csv(file_bytes)
    else:
        raise ValueError(f"Formato no soportado: .{ext}. Solo .xlsx y .csv son aceptados.")

    if len(data_rows) > _MAX_ROWS:
        raise ValueError(f"El archivo tiene {len(data_rows)} filas; el límite es {_MAX_ROWS}.")

    norm_headers = {h: h.strip().lower().replace(" ", "_") for h in headers}
    email_col = _find_email_col(norm_headers)
    actividad_cols = [h for h, n in norm_headers.items() if n not in _METADATA_COLS]

    if not actividad_cols:
        raise ValueError("No se detectaron columnas de actividades en el archivo.")

    actividades = _detect_activity_types(actividad_cols, data_rows)

    filas: list[dict] = []
    warnings: list[str] = []

    for i, row in enumerate(data_rows, start=2):
        email = (row.get(email_col) or "").strip().lower()
        if not email:
            warnings.append(f"Fila {i}: email vacío — omitida")
            continue
        parsed: dict = {"email": email}
        for col in actividad_cols:
            val = (row.get(col) or "").strip()
            parsed[col] = val
        filas.append(parsed)

    return actividades, filas, warnings


def _find_email_col(norm_headers: dict[str, str]) -> str:
    for original, normalized in norm_headers.items():
        if normalized in _EMAIL_COLS:
            return original
    raise ValueError("No se encontró columna de email en el archivo.")


def _detect_activity_types(
    actividad_cols: list[str],
    data_rows: list[dict],
) -> list[dict]:
    result: list[dict] = []
    for col in actividad_cols:
        tipo = _infer_tipo(col, data_rows)
        result.append({"nombre": col, "tipo": tipo})
    return result


def _infer_tipo(col: str, data_rows: list[dict]) -> str:
    non_empty = [r.get(col, "").strip() for r in data_rows if (r.get(col) or "").strip()]
    if not non_empty:
        return "textual"
    for val in non_empty:
        try:
            float(val.replace(",", "."))
        except ValueError:
            return "textual"
    return "numerica"


def _read_xlsx(file_bytes: bytes) -> tuple[list[str], list[dict]]:
    try:
        import openpyxl
    except ImportError as exc:
        raise ImportError("openpyxl es requerido para leer archivos .xlsx") from exc

    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if not rows:
        return [], []

    headers = [str(c).strip() if c is not None else "" for c in rows[0]]
    data_rows = [
        {headers[j]: str(cell).strip() if cell is not None else "" for j, cell in enumerate(row)}
        for row in rows[1:]
    ]
    return headers, data_rows


def _read_csv(file_bytes: bytes) -> tuple[list[str], list[dict]]:
    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("El CSV debe estar guardado en UTF-8.") from exc
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return [], []
    headers = list(reader.fieldnames)
    data_rows = [{k: (v or "").strip() for k, v in row.items()} for row in reader]
    return headers, data_rows
