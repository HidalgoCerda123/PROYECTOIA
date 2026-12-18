"""API de FLOTAPP: la tabla de casos desde dentro (TestClient) y los flujos que la tabla no cubre."""
import json
import logging
import os
import secrets
import shutil
import sys

import pytest
from fastapi.testclient import TestClient

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

from casos import CASOS, abrir_sesiones, ejecutar_caso  # noqa: E402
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
    monkeypatch.setenv("FLOTAPP_ADMIN_USUARIO", "admin")
    monkeypatch.setenv("FLOTAPP_ADMIN_CLAVE", secrets.token_urlsafe(16))
    return datos


@pytest.fixture
def sesiones():
    return abrir_sesiones(TestClient(app))


@pytest.fixture
def cliente(sesiones):
    """Cliente con la sesion del dueno ya iniciada."""
    c = TestClient(app, raise_server_exceptions=False)
    c.headers.update(sesiones["dueno"])
    return c


def subir(cliente, nombre):
    with open(os.path.join(PDFS, nombre), "rb") as f:
        tipo = "image/png" if nombre.endswith(".png") else "application/pdf"
        return cliente.post("/documentos", files={"archivo": (nombre, f.read(), tipo)})


def registrar(cliente, nombre, **correcciones):
    """Sube y confirma: el camino completo de un documento nuevo."""
    r = subir(cliente, nombre)
    assert r.status_code == 202, r.text
    return cliente.post(f"/borradores/{r.json()['borrador_id']}/confirmar", json=correcciones)


# ---- la tabla completa, un caso por prueba
@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_caso(caso, sesiones):
    ok, estado, cuerpo = ejecutar_caso(TestClient(app, raise_server_exceptions=False), caso, sesiones)
    assert ok, f"{caso['id']} {caso['descripcion']}: estado {estado}, cuerpo {cuerpo[:200]}"


def test_tabla_cubre_validos_invalidos_y_estados():
    validos = [c for c in CASOS if c["id"].startswith("V-")]
    invalidos = [c for c in CASOS if c["id"].startswith("I-")]
    assert len(validos) >= 3 and len(invalidos) >= 5
    assert {401, 403, 404, 405, 422} <= {c["estado"] for c in invalidos}
    assert len({c["id"] for c in CASOS}) == len(CASOS)


# ---- flujos de punta a punta
def test_pdf_nuevo_queda_en_borrador_y_se_registra_al_confirmar(cliente, entorno):
    r = subir(cliente, "permiso_efgh34.pdf")
    assert r.status_code == 202 and r.json()["estado_registro"] == "pendiente_confirmacion"
    assert "EFGH34" not in json.loads(entorno.read_text("utf-8"))  # leer no es registrar
    assert cliente.get("/documentos/EFGH34").status_code == 404
    assert subir(cliente, "permiso_efgh34.pdf").json()["borrador_id"] == r.json()["borrador_id"]  # sin releer

    c = cliente.post(f"/borradores/{r.json()['borrador_id']}/confirmar", json={})
    assert c.status_code == 201
    assert c.json() == {"estado_registro": "registrado", "borrador_id": None, "patente": "EFGH34", "titular": None,
                        "tipo": "Permiso de circulacion", "vencimiento": "2099-03-31", "advertencias": []}
    docs = cliente.get("/documentos/EFGH34").json()["documentos"]
    assert docs[0]["estado"] == "VIGENTE" and docs[0]["tiene_archivo"] is True
    assert subir(cliente, "permiso_efgh34.pdf").json()["estado_registro"] == "ya_registrado"
    assert cliente.get("/borradores").json() == []


def test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar(cliente, entorno):
    r = registrar(cliente, "soap_abcd12_nueva_fecha.pdf")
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
    id_aprobacion = registrar(cliente, "soap_abcd12_nueva_fecha.pdf").json()["datos"]["aprobacion_id"]
    decision = cliente.post(f"/aprobaciones/{id_aprobacion}", json={"aprobar": False}).json()
    assert decision["aprobado"] is False and decision["aplicado"] is False
    assert json.loads(entorno.read_text("utf-8"))["ABCD12"]["SOAP"]["vencimiento"] == "2099-03-31"


def subir_lote(cliente, *nombres):
    archivos = []
    for nombre in nombres:
        with open(os.path.join(PDFS, nombre), "rb") as f:
            archivos.append(("archivos", (nombre, f.read(), "image/png" if nombre.endswith(".png") else "application/pdf")))
    return cliente.post("/documentos/lote", files=archivos)


def test_subida_en_masa_asigna_cada_documento_a_su_vehiculo(cliente, entorno):
    antes = entorno.read_text("utf-8")
    r = subir_lote(cliente, "permiso_efgh34.pdf", "soap_abcd12_nueva_fecha.pdf", "foto_revision_efgh34.png",
                   "licencia_juan_perez.pdf", "ilegible.pdf", "no_es_pdf.pdf")
    assert r.status_code == 200, r.text
    lote = r.json()
    assert (lote["total"], lote["leidos"], lote["con_error"]) == (6, 4, 2)
    grupos = {g["clave"]: sorted(g["tipos"]) for g in lote["por_vehiculo"]}
    assert grupos["EFGH34"] == ["Permiso de circulacion", "Revision tecnica"]
    assert grupos["ABCD12"] == ["SOAP"]
    assert any(k.startswith("Conductor: ") for k in grupos)
    fallidos = {x["archivo"]: x["error"]["codigo"] for x in lote["resultados"] if x["error"]}
    assert set(fallidos) == {"ilegible.pdf", "no_es_pdf.pdf"}
    # nada se guarda sin revision: quedan 4 borradores y los datos no cambiaron
    assert len(cliente.get("/borradores").json()) == 4
    assert entorno.read_text("utf-8") == antes
    # y cada borrador sigue el camino normal (confirmar -> registrado)
    efgh = next(x["lectura"] for x in lote["resultados"] if x["archivo"] == "permiso_efgh34.pdf")
    assert cliente.post(f"/borradores/{efgh['borrador_id']}/confirmar", json={}).status_code == 201
    assert cliente.get("/documentos/EFGH34").json()["documentos"][0]["tipo"] == "Permiso de circulacion"


def test_subida_en_masa_no_relee_lo_ya_registrado_ni_duplicados(cliente):
    registrar(cliente, "permiso_efgh34.pdf")
    lote = subir_lote(cliente, "permiso_efgh34.pdf", "foto_revision_efgh34.png", "foto_revision_efgh34.png").json()
    estados = [x["lectura"]["estado_registro"] for x in lote["resultados"]]
    assert estados == ["ya_registrado", "pendiente_confirmacion", "pendiente_confirmacion"]
    assert lote["resultados"][1]["lectura"]["borrador_id"] == lote["resultados"][2]["lectura"]["borrador_id"]
    assert len(cliente.get("/borradores").json()) == 1


def test_subida_en_masa_limita_la_cantidad(cliente, monkeypatch):
    monkeypatch.setattr(config, "MAX_LOTE", 2)
    r = subir_lote(cliente, "permiso_efgh34.pdf", "permiso_efgh34.pdf", "permiso_efgh34.pdf")
    assert r.status_code == 422 and r.json()["codigo"] == "entrada_invalida"
    assert cliente.get("/borradores").json() == []


def test_subida_en_masa_sin_modelo_informa_cada_archivo(cliente, monkeypatch):
    monkeypatch.setenv("FLOTAPP_MODO", "real")
    monkeypatch.setattr(consumir_gemini, "API_KEY", None)
    lote = subir_lote(cliente, "permiso_efgh34.pdf", "foto_revision_efgh34.png").json()
    assert lote["leidos"] == 0
    assert [x["error"]["codigo"] for x in lote["resultados"]] == ["modelo_no_disponible"] * 2


# ---- primer uso: sin FLOTAPP_ADMIN_CLAVE la pagina crea la cuenta del dueno, una sola vez
def test_primer_uso_crea_el_dueno_una_sola_vez(monkeypatch):
    monkeypatch.delenv("FLOTAPP_ADMIN_CLAVE")
    nuevo = TestClient(app, raise_server_exceptions=False)
    assert nuevo.get("/configuracion-inicial").json() == {"pendiente": True}
    assert nuevo.post("/sesiones", json={"usuario": "admin", "clave": "cualquier-cosa"}).status_code == 401

    corta = nuevo.post("/configuracion-inicial", json={"usuario": "revisor", "clave": "corta"})
    assert corta.status_code == 422 and corta.json()["codigo"] == "entrada_invalida"

    r = nuevo.post("/configuracion-inicial", json={"usuario": "revisor", "clave": "una-clave-larga"})
    assert r.status_code == 201 and (r.json()["usuario"], r.json()["rol"]) == ("revisor", "dueno")
    dueno = {"Authorization": f"Bearer {r.json()['token']}"}
    assert nuevo.get("/resumen", headers=dueno).status_code == 200  # entra directo, sin otro login
    assert [u["usuario"] for u in nuevo.get("/usuarios", headers=dueno).json()] == ["revisor"]
    assert nuevo.get("/configuracion-inicial").json() == {"pendiente": False}

    otra = nuevo.post("/configuracion-inicial", json={"usuario": "otra", "clave": "una-clave-larga"})
    assert otra.status_code == 409 and otra.json()["codigo"] == "ya_configurado"
    historial = nuevo.get("/historial", headers=dueno).json()
    assert [(h["usuario"], h["accion"]) for h in historial] == [("revisor", "usuario_creado")]


def test_con_la_clave_en_el_entorno_no_hay_primer_uso(cliente):
    assert cliente.get("/configuracion-inicial").json() == {"pendiente": False}
    r = cliente.post("/configuracion-inicial", json={"usuario": "otra", "clave": "una-clave-larga"})
    assert r.status_code == 409 and r.json()["codigo"] == "ya_configurado"


# ---- falla honesta, limites y errores internos
def test_solo_el_dueno_decide_un_cambio_de_fecha(cliente, sesiones, entorno):
    id_aprobacion = registrar(cliente, "soap_abcd12_nueva_fecha.pdf").json()["datos"]["aprobacion_id"]
    r = cliente.post(f"/aprobaciones/{id_aprobacion}", json={"aprobar": True}, headers=sesiones["encargado"])
    assert r.status_code == 403 and r.json()["codigo"] == "sin_permiso"
    assert json.loads(entorno.read_text("utf-8"))["ABCD12"]["SOAP"]["vencimiento"] == "2099-03-31"
    assert cliente.get(f"/aprobaciones/{id_aprobacion}").status_code == 200  # sigue pendiente para el dueno
    assert [a["id"] for a in cliente.get("/aprobaciones").json()] == [id_aprobacion]
    cliente.post(f"/aprobaciones/{id_aprobacion}", json={"aprobar": False})
    assert cliente.get("/aprobaciones").json() == []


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
    monkeypatch.setattr(logica, "_rag", lambda modo: type("S", (), {"consultar": lambda self, p, **kw: Falla()})())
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
    assert {"200", "202", "401", "413", "422", "503"} <= set(rutas["/documentos"]["post"]["responses"])
    assert {"201", "404", "409", "422"} <= set(rutas["/borradores/{id_borrador}/confirmar"]["post"]["responses"])
    assert {"401", "403", "404", "422"} <= set(rutas["/aprobaciones/{id_aprobacion}"]["post"]["responses"])
    assert "HTTPBearer" in cliente.get("/openapi.json").json()["components"]["securitySchemes"]


def test_patente_inventada_por_el_modelo_no_se_registra(cliente, entorno, monkeypatch):
    """Hallazgo de la corrida real (I-11): ante un PDF sin datos el modelo devolvio la patente "NULL"."""
    monkeypatch.setattr(logica, "extraer_simulado", lambda contenido: json.dumps(
        {"patente": "NULL", "tipo_documento": "Padron", "fecha_vencimiento": None}))
    r = subir(cliente, "permiso_efgh34.pdf")
    assert r.status_code == 422 and r.json()["codigo"] == "documento_ilegible"
    assert "NULL" not in json.loads(entorno.read_text("utf-8"))
