import json
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import miniapp  # noqa: E402


def respuesta(patente="TRGJ.62-6", tipo="SOAP", vencimiento="2027-03-31"):
    return json.dumps({"patente": patente, "tipo_documento": tipo, "fecha_vencimiento": vencimiento})


@pytest.fixture
def datos_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(miniapp, "RUTA_DATOS", str(tmp_path / "data" / "flotapp.json"))
    return tmp_path


# calcular_estado
@pytest.mark.parametrize(
    "dias, esperado",
    [(-1, "VENCIDO"), (0, "POR VENCER"), (30, "POR VENCER"), (31, "VIGENTE")],
)
def test_calcular_estado(dias, esperado):
    assert miniapp.calcular_estado(dias) == esperado


# interpretar_documento
def test_interpretar_quita_digito_verificador():
    assert miniapp.interpretar_documento(respuesta()) == ("TRGJ62", "SOAP", "2027-03-31")


def test_interpretar_padron_sin_vencimiento():
    assert miniapp.interpretar_documento(respuesta(tipo="Padron", vencimiento=None))[2] is None


def test_interpretar_tipo_invalido():
    with pytest.raises(RuntimeError, match="no reconocido"):
        miniapp.interpretar_documento(respuesta(tipo="Licencia"))


def test_interpretar_fecha_invalida():
    with pytest.raises(RuntimeError, match="invalida"):
        miniapp.interpretar_documento(respuesta(vencimiento="31/03/2027"))


def test_interpretar_json_roto():
    with pytest.raises(RuntimeError, match="formato inesperado"):
        miniapp.interpretar_documento("no es json")


# patente_valida
@pytest.mark.parametrize("patente", ["TRGJ62", "AB1234", "ABC12"])
def test_patente_valida(patente):
    assert miniapp.patente_valida(patente)


@pytest.mark.parametrize("patente", ["", "TRGJ6", "1234AB", "TRGJ621"])
def test_patente_invalida(patente):
    assert not miniapp.patente_valida(patente)


# construir_resumen
def test_resumen_ordena_y_calcula_estados():
    datos = {
        "TRGJ62": {
            "Padron": {"vencimiento": None},
            "SOAP": {"vencimiento": "2027-01-15"},
            "Revision tecnica": {"vencimiento": "2026-11-20"},
        }
    }
    filas = miniapp.construir_resumen(datos, hoy=date(2026, 11, 14))
    assert [(f[1], f[4]) for f in filas] == [
        ("Revision tecnica", "POR VENCER"),
        ("SOAP", "VIGENTE"),
        ("Padron", "SIN VENCIMIENTO"),
    ]


# persistencia
def test_guardar_y_cargar(datos_tmp):
    miniapp.guardar_datos({"TRGJ62": {}})
    assert miniapp.cargar_datos() == {"TRGJ62": {}}
    assert not os.path.exists(miniapp.RUTA_DATOS + ".tmp")


def test_cargar_sin_archivo(datos_tmp):
    assert miniapp.cargar_datos() == {}


def test_cargar_archivo_danado(datos_tmp):
    os.makedirs(os.path.dirname(miniapp.RUTA_DATOS))
    with open(miniapp.RUTA_DATOS, "w") as f:
        f.write("{roto")
    with pytest.raises(RuntimeError, match="danado"):
        miniapp.cargar_datos()


# registrar_documento: cache por hash
def test_registrar_usa_cache_en_segunda_subida(datos_tmp, monkeypatch):
    pdf = datos_tmp / "soap.pdf"
    pdf.write_bytes(b"%PDF-1.4 contenido")
    llamadas = []

    monkeypatch.setattr(miniapp, "API_KEY", "x")

    def falso_consultar(url, body):
        llamadas.append(1)
        return respuesta()

    monkeypatch.setattr(miniapp, "consultar_gemini", falso_consultar)

    primera = miniapp.registrar_documento(str(pdf))
    segunda = miniapp.registrar_documento(str(pdf))

    assert primera == ("TRGJ62", "SOAP", "2027-03-31", False)
    assert segunda == ("TRGJ62", "SOAP", "2027-03-31", True)
    assert len(llamadas) == 1


def test_leer_pdf_rechaza_no_pdf(tmp_path):
    with pytest.raises(ValueError, match="no es un PDF"):
        miniapp.leer_pdf(str(tmp_path / "foto.png"))


# reemplazo de una fecha ya registrada: exige aprobacion humana
def _registrar_con_fecha(datos_tmp, monkeypatch, vencimiento, aprobar=None, contenido=b"%PDF-1 a"):
    pdf = datos_tmp / "doc.pdf"
    pdf.write_bytes(contenido)
    monkeypatch.setattr(miniapp, "API_KEY", "x")
    monkeypatch.setattr(miniapp, "consultar_gemini", lambda url, body: respuesta(vencimiento=vencimiento))
    return miniapp.registrar_documento(str(pdf), aprobar)


def test_cambio_de_fecha_sin_aprobacion_se_rechaza(datos_tmp, monkeypatch):
    _registrar_con_fecha(datos_tmp, monkeypatch, "2027-03-31")
    with pytest.raises(RuntimeError, match="no aprobado"):
        _registrar_con_fecha(datos_tmp, monkeypatch, "2028-03-31", contenido=b"%PDF-1 b")
    assert miniapp.cargar_datos()["TRGJ62"]["SOAP"]["vencimiento"] == "2027-03-31"


def test_cambio_de_fecha_aprobado_reemplaza(datos_tmp, monkeypatch):
    _registrar_con_fecha(datos_tmp, monkeypatch, "2027-03-31")
    vistos = []
    _registrar_con_fecha(datos_tmp, monkeypatch, "2028-03-31", lambda c: vistos.append(c) or True, b"%PDF-1 b")
    assert miniapp.cargar_datos()["TRGJ62"]["SOAP"]["vencimiento"] == "2028-03-31"
    assert vistos[0]["vencimiento_actual"] == "2027-03-31"


def test_primer_registro_no_pide_aprobacion(datos_tmp, monkeypatch):
    assert _registrar_con_fecha(datos_tmp, monkeypatch, "2027-03-31")[2] == "2027-03-31"
