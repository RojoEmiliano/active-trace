"""El padrón acepta los encabezados con los que exporta Moodle y explica los archivos que no puede leer."""
import pytest

from app.services.padron_parser import parse_padron_file


def test_acepta_encabezados_de_moodle():
    csv = "Nombre,Apellido(s),Dirección de correo\nZoe,Prueba,Zoe@Example.com\n".encode()
    filas, warnings = parse_padron_file(csv, "padron.csv")
    assert filas == [{"nombre": "Zoe", "apellidos": "Prueba", "email": "zoe@example.com"}]
    assert warnings == []


def test_acepta_variantes_en_singular():
    csv = b"nombre,apellido,correo,comision\nLeo,Test,leo@example.com,B\n"
    filas, _ = parse_padron_file(csv, "padron.csv")
    assert filas[0]["apellidos"] == "Test"
    assert filas[0]["email"] == "leo@example.com"
    assert filas[0]["comision"] == "B"


def test_archivo_que_no_es_utf8_da_un_error_claro():
    with pytest.raises(ValueError, match="UTF-8"):
        parse_padron_file("nombre,apellidos,email\nJosé,Pérez,j@example.com\n".encode("latin-1"), "p.csv")


def test_columnas_faltantes_se_nombran():
    with pytest.raises(ValueError, match="email"):
        parse_padron_file(b"nombre,apellidos\nZoe,Prueba\n", "p.csv")
