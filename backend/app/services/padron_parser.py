"""
app/services/padron_parser.py — Parser de archivos de padrón xlsx/csv (C-09).

Función principal:
    parse_padron_file(file_bytes, filename) -> tuple[list[dict], list[str]]

Columnas esperadas (case-insensitive): nombre, apellidos, email, comision (opcional).
Filas con email vacío → warning + skip.
Límite: 5000 filas (ValueError si se supera).
Formatos soportados: .xlsx (openpyxl), .csv (csv.DictReader, utf-8-sig BOM).
"""
from __future__ import annotations

import csv
import io

_MAX_ROWS = 5000
_REQUIRED_COLS = {"nombre", "apellidos", "email"}
_OPTIONAL_COLS = {"comision"}
# Otros nombres con los que llegan las mismas columnas; los primeros son los de Moodle.
_ALIASES = {
    "apellido(s)": "apellidos",
    "dirección_de_correo": "email",
    "dirección_email": "email",
    "email_address": "email",
    "apellido": "apellidos",
    "correo": "email",
    "comisión": "comision",
}


def parse_padron_file(
    file_bytes: bytes,
    filename: str,
) -> tuple[list[dict], list[str]]:
    """Parsea un archivo de padrón xlsx o csv.

    Returns:
        (filas, warnings) — lista de dicts normalizados + lista de advertencias

    Raises:
        ValueError: extensión no soportada, >5000 filas, o columnas requeridas ausentes
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "xlsx":
        return _parse_xlsx(file_bytes)
    if ext == "csv":
        return _parse_csv(file_bytes)
    raise ValueError(f"Formato no soportado: .{ext}. Solo .xlsx y .csv son aceptados.")


def _normalize_headers(headers: list[str]) -> dict[str, str]:
    """Mapea nombre de columna real → nombre canónico (lower stripped)."""
    mapping: dict[str, str] = {}
    for h in headers:
        key = h.strip().lower().replace(" ", "_")
        key = _ALIASES.get(key, key)
        if key in _REQUIRED_COLS | _OPTIONAL_COLS and key not in mapping.values():
            mapping[h] = key
    return mapping


def _validate_columns(mapping: dict[str, str]) -> None:
    found = set(mapping.values())
    missing = _REQUIRED_COLS - found
    if missing:
        raise ValueError(f"Columnas requeridas faltantes: {sorted(missing)}")


def _build_row(raw: dict, mapping: dict[str, str], row_num: int) -> tuple[dict | None, str | None]:
    """Construye un dict normalizado; retorna (None, warning) si email vacío."""
    row: dict = {}
    for original, canonical in mapping.items():
        row[canonical] = (raw.get(original) or "").strip()
    email = row.get("email", "").lower().strip()
    if not email:
        return None, f"Fila {row_num}: email vacío — omitida"
    row["email"] = email
    return row, None


def _parse_xlsx(file_bytes: bytes) -> tuple[list[dict], list[str]]:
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

    headers = [str(c) if c is not None else "" for c in rows[0]]
    mapping = _normalize_headers(headers)
    _validate_columns(mapping)

    data_rows = rows[1:]
    if len(data_rows) > _MAX_ROWS:
        raise ValueError(f"El archivo tiene {len(data_rows)} filas; el límite es {_MAX_ROWS}.")

    filas: list[dict] = []
    warnings: list[str] = []
    for i, raw_row in enumerate(data_rows, start=2):
        raw = dict(zip(headers, [str(c) if c is not None else "" for c in raw_row]))
        parsed, warn = _build_row(raw, mapping, i)
        if warn:
            warnings.append(warn)
        else:
            assert parsed is not None
            filas.append(parsed)

    return filas, warnings


def _parse_csv(file_bytes: bytes) -> tuple[list[dict], list[str]]:
    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("El CSV debe estar guardado en UTF-8.") from exc
    reader = csv.DictReader(io.StringIO(text))

    if reader.fieldnames is None:
        return [], []

    mapping = _normalize_headers(list(reader.fieldnames))
    _validate_columns(mapping)

    filas: list[dict] = []
    warnings: list[str] = []
    for i, raw in enumerate(reader, start=2):
        if len(filas) >= _MAX_ROWS:
            raise ValueError(f"El archivo supera el límite de {_MAX_ROWS} filas.")
        parsed, warn = _build_row(dict(raw), mapping, i)
        if warn:
            warnings.append(warn)
        else:
            assert parsed is not None
            filas.append(parsed)

    return filas, warnings
