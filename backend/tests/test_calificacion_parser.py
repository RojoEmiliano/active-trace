"""
tests/test_calificacion_parser.py — TDD tests para calificacion_parser (C-10, Task 9.1).

Tests unitarios puros — no requieren DB.

Strict TDD:
  RED:  detecta actividades numéricas
  GREEN: implementar
  TRIANGULATE:
    - detecta actividades textuales
    - ignora columnas metadato
    - fila sin email → warning + skip
    - >5000 filas → ValueError
    - archivo sin columna email → ValueError
"""
import csv
import io

import pytest

from app.services.calificacion_parser import parse_calificacion_file


def _csv_bytes(rows: list[dict], headers: list[str] | None = None) -> bytes:
    buf = io.StringIO()
    if headers is None and rows:
        headers = list(rows[0].keys())
    w = csv.DictWriter(buf, fieldnames=headers or [])
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _xlsx_bytes(rows: list[dict]) -> bytes:
    import openpyxl, io as _io
    wb = openpyxl.Workbook()
    ws = wb.active
    if rows:
        ws.append(list(rows[0].keys()))
        for r in rows:
            ws.append(list(r.values()))
    buf = _io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class TestCalificacionParser:

    def test_detecta_actividades_numericas(self):
        """RED → GREEN: columnas con valores numéricos → tipo 'numerica'."""
        rows = [
            {"nombre": "Ana", "email": "ana@x.com", "TP1": "80", "TP2": "55"},
            {"nombre": "Luis", "email": "luis@x.com", "TP1": "70", "TP2": "90"},
        ]
        data = _csv_bytes(rows)

        actividades, filas, warnings = parse_calificacion_file(data, "notas.csv")

        tipos = {a["nombre"]: a["tipo"] for a in actividades}
        assert tipos["TP1"] == "numerica"
        assert tipos["TP2"] == "numerica"
        assert len(filas) == 2
        assert warnings == []

    def test_detecta_actividades_textuales(self):
        """TRIANGULATE: columnas con valores no numéricos → tipo 'textual'."""
        rows = [
            {"nombre": "Ana", "email": "ana@x.com", "Trabajo": "Satisfactorio"},
            {"nombre": "Luis", "email": "luis@x.com", "Trabajo": "No entregado"},
        ]
        data = _csv_bytes(rows)

        actividades, filas, warnings = parse_calificacion_file(data, "notas.csv")

        tipos = {a["nombre"]: a["tipo"] for a in actividades}
        assert tipos["Trabajo"] == "textual"

    def test_ignora_columnas_metadato(self):
        """TRIANGULATE: nombre, apellidos, email, dni, legajo → no son actividades."""
        rows = [
            {"nombre": "Ana", "apellidos": "G", "email": "ana@x.com", "dni": "123", "legajo": "L1", "TP1": "80"},
        ]
        data = _csv_bytes(rows)

        actividades, filas, warnings = parse_calificacion_file(data, "notas.csv")

        nombres_act = {a["nombre"] for a in actividades}
        assert "nombre" not in nombres_act
        assert "apellidos" not in nombres_act
        assert "email" not in nombres_act
        assert "dni" not in nombres_act
        assert "TP1" in nombres_act

    def test_fila_sin_email_genera_warning_y_se_omite(self):
        """TRIANGULATE: fila sin email → warning + skip."""
        rows = [
            {"nombre": "Ana", "email": "", "TP1": "80"},
            {"nombre": "Luis", "email": "luis@x.com", "TP1": "70"},
        ]
        data = _csv_bytes(rows)

        actividades, filas, warnings = parse_calificacion_file(data, "notas.csv")

        assert len(filas) == 1
        assert len(warnings) == 1

    def test_mas_de_5000_filas_lanza_valueerror(self):
        """TRIANGULATE: >5000 filas → ValueError."""
        rows = [{"nombre": f"N{i}", "email": f"u{i}@x.com", "TP1": str(i)} for i in range(5001)]
        data = _xlsx_bytes(rows)

        with pytest.raises(ValueError, match="5000"):
            parse_calificacion_file(data, "notas.xlsx")

    def test_sin_columna_email_lanza_valueerror(self):
        """TRIANGULATE: sin columna email → ValueError."""
        rows = [{"nombre": "Ana", "TP1": "80"}]
        data = _csv_bytes(rows)

        with pytest.raises(ValueError):
            parse_calificacion_file(data, "notas.csv")


def test_acepta_los_encabezados_de_moodle():
    archivo = _csv_bytes([{
        "Nombre": "Ana", "Apellido(s)": "Ruiz", "Número de ID": "7",
        "Dirección de correo": "ana@utn.edu", "Tarea: TP 1 (Real)": "80",
    }])
    actividades, filas, _ = parse_calificacion_file(archivo, "notas.csv")
    assert actividades == [{"nombre": "Tarea: TP 1 (Real)", "tipo": "numerica"}]
    assert filas[0]["email"] == "ana@utn.edu"


def test_csv_en_otra_codificacion_explica_el_problema():
    with pytest.raises(ValueError, match="UTF-8"):
        parse_calificacion_file("email,Práctico\na@b.c,1".encode("latin-1"), "notas.csv")
