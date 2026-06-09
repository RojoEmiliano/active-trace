"""
tests/test_padron_parser.py — TDD tests para padron_parser (C-09, Task 10.2).

No requiere DB. Tests unitarios puros.

Strict TDD:
  RED:  parse xlsx con columnas correctas
  GREEN: implementar
  TRIANGULATE:
    - parse csv con BOM
    - fila sin email → warning + skip
    - >5000 filas → ValueError
    - extensión no soportada → ValueError
    - columnas faltantes → ValueError
"""
import csv
import io
import uuid

import pytest

from app.services.padron_parser import parse_padron_file


def _make_csv(rows: list[dict], headers: list[str] | None = None, bom: bool = False) -> bytes:
    buf = io.StringIO()
    if headers is None and rows:
        headers = list(rows[0].keys())
    w = csv.DictWriter(buf, fieldnames=headers or [])
    w.writeheader()
    w.writerows(rows)
    content = buf.getvalue()
    if bom:
        content = "﻿" + content
    return content.encode("utf-8")


def _make_xlsx(rows: list[dict], headers: list[str] | None = None) -> bytes:
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    if headers is None and rows:
        headers = list(rows[0].keys())
    ws.append(headers or [])
    for row in rows:
        ws.append([row.get(h, "") for h in (headers or [])])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


SAMPLE_ROWS = [
    {"nombre": "Ana", "apellidos": "García", "email": "ana@example.com", "comision": "A"},
    {"nombre": "Luis", "apellidos": "Pérez", "email": "luis@example.com", "comision": "B"},
]


class TestParseCsv:

    def test_csv_parse_retorna_filas_correctas(self):
        """RED → GREEN: csv estándar con columnas correctas."""
        data = _make_csv(SAMPLE_ROWS)

        filas, warnings = parse_padron_file(data, "padron.csv")

        assert len(filas) == 2
        assert filas[0]["email"] == "ana@example.com"
        assert warnings == []

    def test_csv_con_bom_se_parsea_correctamente(self):
        """TRIANGULATE: csv con BOM utf-8-sig (Excel export)."""
        data = _make_csv(SAMPLE_ROWS, bom=True)

        filas, warnings = parse_padron_file(data, "padron.csv")

        assert len(filas) == 2

    def test_fila_sin_email_genera_warning_y_se_omite(self):
        """TRIANGULATE: fila con email vacío → warning + skip."""
        rows = [
            {"nombre": "Ana", "apellidos": "G", "email": ""},
            {"nombre": "Luis", "apellidos": "P", "email": "luis@example.com"},
        ]
        data = _make_csv(rows)

        filas, warnings = parse_padron_file(data, "padron.csv")

        assert len(filas) == 1
        assert len(warnings) == 1
        assert "email vacío" in warnings[0]

    def test_csv_columnas_faltantes_lanza_valueerror(self):
        """TRIANGULATE: columnas requeridas ausentes → ValueError."""
        rows = [{"nombre": "Ana", "email": "ana@example.com"}]
        data = _make_csv(rows, headers=["nombre", "email"])

        with pytest.raises(ValueError, match="apellidos"):
            parse_padron_file(data, "padron.csv")

    def test_extension_no_soportada_lanza_valueerror(self):
        """TRIANGULATE: .txt → ValueError."""
        with pytest.raises(ValueError, match="no soportado"):
            parse_padron_file(b"data", "padron.txt")


class TestParseXlsx:

    def test_xlsx_parse_retorna_filas_correctas(self):
        """RED → GREEN: xlsx estándar con columnas correctas."""
        data = _make_xlsx(SAMPLE_ROWS)

        filas, warnings = parse_padron_file(data, "padron.xlsx")

        assert len(filas) == 2
        assert filas[1]["apellidos"] == "Pérez"

    def test_xlsx_mas_de_5000_filas_lanza_valueerror(self):
        """TRIANGULATE: >5000 filas → ValueError."""
        rows = [{"nombre": f"N{i}", "apellidos": f"A{i}", "email": f"u{i}@x.com"} for i in range(5001)]
        data = _make_xlsx(rows)

        with pytest.raises(ValueError, match="5000"):
            parse_padron_file(data, "padron.xlsx")
