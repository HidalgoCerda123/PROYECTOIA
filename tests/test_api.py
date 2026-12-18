"""API de FLOTAPP: la tabla de casos desde dentro (TestClient) y los flujos que la tabla no cubre."""
import json
import logging
import os
import shutil
import sys

import pytest
from fastapi.testclient import TestClient

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

from casos import CASOS, ejecutar_caso  # noqa: E402
from servicio import config, logica  # noqa: E402
from servicio.main import app  # noqa: E402

import consumir_gemini  # noqa: E402,I001  (despues de servicio: su __init__ agrega src/ al path)

PDFS = os.path.join(RAIZ, "tests", "pdfs_demo")


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    """Cada prueba usa su propia copia de los datos de demo y su propio SQLite de aprobaciones."""
    datos = tmp_path / "flotapp.json"
    shutil.copy(os.path.join(RAIZ, "tests", "datos_demo.json"), datos)
    monkeypatch.setenv("FLOTAPP_MODO", "simulado")
    monkeypatch.setenv("FLOTAPP_DATOS", str(datos))
    monkeypatch.setenv("FLOTAPP_SUPERVISION", str(tmp_path / "supervision.sqlite"))
    return datos


@pytest.fixture
def cliente():
    return TestClient(app, raise_server_exceptions=False)


def subir(cliente, nombre):
    with open(os.path.join(PDFS, nombre), "rb") as f:
        return cliente.post("/documentos", files={"archivo": (nombre, f.read(), "application/pdf")})


# ---- la tabla completa, un caso por prueba
@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_caso(cliente, caso):
    ok, estado, cuerpo = ejecutar_caso(cliente, caso)
    assert ok, f"{caso['id']} {caso['descripcion']}: estado {estado}, cuerpo {cuerpo[:200]}"


def test_tabla_cubre_validos_invalidos_y_estados():
    validos = [c for c in CASOS if c["id"].startswith("V-")]
    invalidos = [c for c in CASOS if c["id"].startswith("I-")]
    assert len(validos) >= 3 and len(invalidos) >= 5
    assert {404, 405, 422} <= {c["estado"] for c in invalidos}
    assert len({c["id"] for c in CASOS}) == len(CASOS)


# ---- flujos de punta a punta
def test_pdf_nuevo_se_registra_y_aparece_en_la_patente(cliente, entorno):
    r = subir(cliente, "permiso_efgh34.pdf")
    assert r.status_code == 201
    assert r.json() == {"patente": "EFGH34", "tipo": "Permiso de circulacion",
                        "vencimiento": "2099-03-31", "estado_registro": "registrado"}
    docs = cliente.get("/documentos/EFGH34").json()["documentos"]
    assert docs[0]["estado"] == "VIGENTE"
    assert subir(cliente, "permiso_efgh34.pdf").json()["estado_registro"] == "ya_registrado"


def test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar(cliente, entorno):
    r = subir(cliente, "soap_abcd12_nueva_fecha.pdf")
    assert r.status_code == 409
    id_aprobacion = r.json()["datos"]["aprobacion_id"]
    assert json.loads(entorno.read_text("utf-8"))["ABCD12"]["SOAP"]["vencimiento"] == "2099-03-31"  # nada cambio

    pendiente = cliente.get(f"/aprobaciones/{id_aprobacion}").json()["propuesta"]
    assert (pendiente["vencimiento_actual"], pendiente["vencimiento_nuevo"]) == ("2099-03-31", "2100-03-31")

    decision = cliente.post(f"/aprobaciones/{id_aprobacion}", json={"aprobar": True})
    assert decision.json() == {"id": id_aprobacion, "aprobado": True, "aplicado": True}
    soap = json.loads(entorno.read_text("utf-8"))["ABCD12"]["SOAP"]
    assert soap["vencimiento"] == "2100-03-31" and soap["archivo"] == "soap_abcd12_nueva_fecha.pdf"

    assert cliente.post(f"/aprobaciones/{id_aprobacion}", json={"aprobar": True}).status_code == 404  # ya decidida


def test_rechazo_humano_mantiene_la_fecha(cliente, entorno):
    id_aprobacion = subir(cliente, "soap_abcd12_nueva_fecha.pdf").json()["datos"]["aprobacion_id"]
    decision = cliente.post(f"/aprobaciones/{id_aprobacion}", json={"aprobar": False}).json()
    assert decision["aprobado"] is False and decision["aplicado"] is False
    assert json.loads(entorno.read_text("utf-8"))["ABCD12"]["SOAP"]["vencimiento"] == "2099-03-31"


# ---- falla honesta, limites y errores internos
def test_modelo_real_sin_llave_responde_503(cliente, monkeypatch):
    monkeypatch.setenv("FLOTAPP_MODO", "real")
    monkeypatch.setattr(consumir_gemini, "API_KEY", None)
    assert cliente.get("/salud").json() == {"estado": "ok", "modelo_activo": "real"}
    r = cliente.post("/consultas", json={"pregunta": "¿Qué cubre el SOAP?"})
    assert r.status_code == 503 and r.json()["codigo"] == "modelo_no_disponible"
    assert subir(cliente, "permiso_efgh34.pdf").status_code == 503


def test_pdf_demasiado_grande_responde_413(cliente, monkeypatch):
    monkeypatch.setattr(config, "MAX_PDF_BYTES", 100)
    r = subir(cliente, "permiso_efgh34.pdf")
    assert r.status_code == 413 and r.json()["codigo"] == "archivo_muy_grande"


def test_error_del_rag_no_se_devuelve_como_200(cliente, monkeypatch):
    class Falla:
        metricas = {"error": "RuntimeError"}
        respuesta, fuentes, trace_id = "No pude responder", [], "x"
    monkeypatch.setattr(logica, "_rag", lambda modo: type("S", (), {"consultar": lambda self, p: Falla()})())
    r = cliente.post("/consultas", json={"pregunta": "hola"})
    assert r.status_code == 503


def test_500_es_generico_y_no_filtra_detalles(cliente, monkeypatch):
    def falla():
        raise RuntimeError("CLAVE-INTERNA c:\\secretos\\base.db")
    monkeypatch.setattr(logica, "resumen", falla)
    r = cliente.get("/resumen")
    assert r.status_code == 500 and r.json()["codigo"] == "error_interno"
    assert "CLAVE-INTERNA" not in r.text and "secretos" not in r.text


def test_422_no_devuelve_lo_que_envio_el_usuario(cliente):
    r = cliente.post("/consultas", json={"pregunta": "ana.perez@example.com " + "x" * 600})
    assert r.status_code == 422 and "ana.perez" not in r.text


def test_cuerpo_con_bytes_invalidos_usa_el_formato_comun(cliente):
    r = cliente.post("/consultas", content=bytes([0xFF, 0xFE, 0x7B]), headers={"content-type": "application/json"})
    assert r.status_code in (400, 422) and {"codigo", "mensaje"} <= set(r.json())


# ---- trazabilidad
def test_cada_respuesta_trae_trace_id_y_el_log_no_guarda_la_pregunta(cliente, caplog):
    pregunta = "Soy ana.perez@example.com, ¿qué cubre el SOAP?"
    with caplog.at_level(logging.DEBUG):
        r = cliente.post("/consultas", json={"pregunta": pregunta})
    assert len(r.headers["X-Trace-Id"]) == 12
    assert "ana.perez" not in caplog.text and pregunta not in caplog.text
    assert '"ruta": "/consultas"' in caplog.text


def test_errores_documentados_en_openapi(cliente):
    rutas = cliente.get("/openapi.json").json()["paths"]
    assert {"422", "500", "503"} <= set(rutas["/consultas"]["post"]["responses"])
    assert {"404", "422"} <= set(rutas["/documentos/{patente}"]["get"]["responses"])
    assert {"200", "201", "409", "413", "422", "503"} <= set(rutas["/documentos"]["post"]["responses"])
    assert {"404", "422"} <= set(rutas["/aprobaciones/{id_aprobacion}"]["post"]["responses"])


def test_patente_inventada_por_el_modelo_no_se_registra(cliente, entorno, monkeypatch):
    """Hallazgo de la corrida real (I-11): ante un PDF sin datos el modelo devolvio la patente "NULL"."""
    monkeypatch.setattr(logica, "extraer_simulado", lambda contenido: json.dumps(
        {"patente": "NULL", "tipo_documento": "Padron", "fecha_vencimiento": None}))
    r = subir(cliente, "permiso_efgh34.pdf")
    assert r.status_code == 422 and r.json()["codigo"] == "documento_ilegible"
    assert "NULL" not in json.loads(entorno.read_text("utf-8"))
