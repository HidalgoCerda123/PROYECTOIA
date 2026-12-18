"""Funciones agregadas para que FLOTAPP sea util en el dia a dia (Gate 3, version 0.4):
revision antes de guardar, recordatorios, calendario .ics, fechas legales, originales, fotos, licencias,
mantenciones, usuarios/roles e historial."""
import json
import os
import secrets
import shutil
import sys
from datetime import date

import pytest
from fastapi.testclient import TestClient

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tests", "pdfs_demo"))

from casos import abrir_sesiones  # noqa: E402
from generar_pdfs import pdf_minimo  # noqa: E402
from servicio import calendario_legal, ics, logica, recordatorios  # noqa: E402
from servicio.main import app  # noqa: E402

PDFS = os.path.join(RAIZ, "tests", "pdfs_demo")


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    datos = tmp_path / "flotapp.json"
    shutil.copy(os.path.join(RAIZ, "tests", "datos_demo.json"), datos)
    monkeypatch.setenv("FLOTAPP_MODO", "simulado")
    monkeypatch.setenv("FLOTAPP_DATOS", str(datos))
    monkeypatch.setenv("FLOTAPP_SUPERVISION", str(tmp_path / "s.sqlite"))
    monkeypatch.setenv("FLOTAPP_ADMIN_CLAVE", secrets.token_urlsafe(16))
    for var in ("SMTP_HOST", "SMTP_USUARIO", "SMTP_CLAVE", "SMTP_REMITENTE", "AVISOS_CORREO_PARA"):
        monkeypatch.delenv(var, raising=False)
    return tmp_path


@pytest.fixture
def sesiones():
    return abrir_sesiones(TestClient(app))


@pytest.fixture
def cliente(sesiones):
    c = TestClient(app, raise_server_exceptions=False)
    c.headers.update(sesiones["dueno"])
    return c


def subir(cliente, nombre=None, contenido=None, tipo="application/pdf"):
    if contenido is None:
        with open(os.path.join(PDFS, nombre), "rb") as f:
            contenido = f.read()
    return cliente.post("/documentos", files={"archivo": (nombre, contenido, tipo)})


def confirmar(cliente, r, **correcciones):
    return cliente.post(f"/borradores/{r.json()['borrador_id']}/confirmar", json=correcciones)


# ---------------------------------------------------------------- revisar antes de guardar
def test_la_correccion_humana_es_lo_que_se_guarda_y_cuenta_en_las_metricas(cliente, entorno):
    r = subir(cliente, "permiso_efgh34.pdf")
    c = confirmar(cliente, r, vencimiento="2099-03-30")  # la persona corrige la fecha leida
    assert c.status_code == 201 and c.json()["vencimiento"] == "2099-03-30"
    assert json.loads((entorno / "flotapp.json").read_text("utf-8"))["EFGH34"]["Permiso de circulacion"][
        "vencimiento"] == "2099-03-30"
    m = cliente.get("/metricas/lectura").json()
    assert (m["confirmados"], m["con_correccion"], m["tasa_acierto"]) == (1, 1, 0.0)
    assert m["correcciones_por_campo"] == {"vencimiento": 1}


def test_descartar_un_borrador_no_registra_nada(cliente, entorno):
    r = subir(cliente, "permiso_efgh34.pdf")
    assert cliente.delete(f"/borradores/{r.json()['borrador_id']}").json()["descartado"] is True
    assert "EFGH34" not in json.loads((entorno / "flotapp.json").read_text("utf-8"))
    assert cliente.get("/metricas/lectura").json()["descartados"] == 1
    assert not os.listdir(entorno / "archivos" / "pendientes")


def test_confirmar_con_patente_invalida_o_licencia_sin_titular_es_422(cliente):
    r = subir(cliente, "permiso_efgh34.pdf")
    assert confirmar(cliente, r, patente="ABC").status_code == 422
    assert confirmar(cliente, r, tipo="Licencia de conducir").status_code == 422  # sin titular
    assert cliente.get(f"/borradores/{r.json()['borrador_id']}").status_code == 200  # sigue pendiente


# ---------------------------------------------------------------- fechas legales
def test_advertencia_cuando_la_fecha_no_calza_con_el_calendario_legal(cliente):
    pdf = pdf_minimo(["PATENTE: EFGH34 TIPO: Permiso de circulacion VENCE: 2099-04-30"])
    r = subir(cliente, "permiso_raro.pdf", pdf)
    assert r.status_code == 202 and "31 de marzo" in r.json()["advertencias"][0]
    assert confirmar(cliente, r).status_code == 201  # es una advertencia: decide la persona


@pytest.mark.parametrize("patente, mes", [("ABCD19", 1), ("ABCD10", 2), ("ABCD12", 5), ("AB1234", 7), ("ABC18", 11)])
def test_revision_tecnica_segun_ultimo_digito(patente, mes):
    assert calendario_legal.mes_por_patente(patente) == mes
    s = calendario_legal.sugerencias(patente, hoy=date(2026, 12, 17))
    rt = next(x for x in s["sugerencias"] if x["tipo"] == "Revision tecnica")
    assert date.fromisoformat(rt["vencimiento_sugerido"]).month == mes
    assert calendario_legal.advertencias("Revision tecnica", patente, rt["vencimiento_sugerido"]) == []


def test_sugerencia_de_31_de_marzo_salta_al_anio_siguiente_si_ya_paso():
    s = calendario_legal.sugerencias("ABCD12", hoy=date(2027, 4, 1))
    assert s["sugerencias"][0]["vencimiento_sugerido"] == "2028-03-31"


# ---------------------------------------------------------------- foto, licencia y original
def test_foto_png_se_lee_y_el_original_se_descarga_identico(cliente):
    r = subir(cliente, "foto_revision_efgh34.png", tipo="image/png")
    assert r.status_code == 202 and r.json()["tipo"] == "Revision tecnica" and r.json()["advertencias"] == []
    assert confirmar(cliente, r).status_code == 201
    d = cliente.get("/documentos/EFGH34/archivo", params={"tipo": "Revision tecnica"})
    with open(os.path.join(PDFS, "foto_revision_efgh34.png"), "rb") as f:
        assert d.status_code == 200 and d.content == f.read() and d.headers["content-type"] == "image/png"


def test_png_con_extension_pdf_se_rechaza(cliente):
    with open(os.path.join(PDFS, "foto_revision_efgh34.png"), "rb") as f:
        r = subir(cliente, "engano.pdf", f.read())
    assert r.status_code == 422 and r.json()["codigo"] == "archivo_invalido"


def test_licencia_se_registra_por_titular_y_se_renueva(cliente):
    r = subir(cliente, "licencia_juan_perez.pdf")
    assert r.json()["patente"] is None and r.json()["titular"] == "Juan Perez Soto"
    assert confirmar(cliente, r).status_code == 201
    conductores = cliente.get("/resumen").json()["conductores"]
    assert conductores[0]["titular"] == "Juan Perez Soto" and conductores[0]["documentos"][0]["estado"] == "VIGENTE"
    nueva = pdf_minimo(["TITULAR: JUAN PEREZ SOTO TIPO: Licencia de conducir VENCE: 2100-06-30"])
    assert confirmar(cliente, subir(cliente, "renovada.pdf", nueva)).status_code == 201
    conductores = cliente.get("/resumen").json()["conductores"]
    assert len(conductores) == 1 and conductores[0]["documentos"][0]["vencimiento"] == "2100-06-30"
    descarga = cliente.get(f"/conductores/{conductores[0]['id']}/archivo")
    assert descarga.status_code == 200 and descarga.content.startswith(b"%PDF")


def test_nuevos_tipos_de_documento(cliente):
    for tipo in ("Certificado de gases", "Seguro automotriz"):
        r = subir(cliente, f"{tipo}.pdf", pdf_minimo([f"PATENTE: EFGH34 TIPO: {tipo} VENCE: 2099-07-31"]))
        assert confirmar(cliente, r).status_code == 201
    tipos = {d["tipo"] for d in cliente.get("/documentos/EFGH34").json()["documentos"]}
    assert tipos == {"Certificado de gases", "Seguro automotriz"}


# ---------------------------------------------------------------- mantenciones
@pytest.mark.parametrize("km_actual, estado", [(55000, "VIGENTE"), (59000, "POR VENCER"), (61000, "VENCIDO")])
def test_mantencion_por_kilometraje(cliente, km_actual, estado):
    r = cliente.put("/vehiculos/ABCD12/mantencion", json={"km_actual": km_actual, "ultima_km": 50000, "cada_km": 10000})
    assert r.status_code == 200 and r.json()["estado"] == estado and r.json()["proxima_km"] == 60000
    assert cliente.get("/documentos/ABCD12").json()["mantencion"]["estado"] == estado


# ---------------------------------------------------------------- calendario .ics
def test_ics_valido_con_alarmas_y_solo_fechas_futuras(cliente):
    r = cliente.get("/calendario.ics")
    assert r.headers["content-type"].startswith("text/calendar")
    assert "attachment" in r.headers["content-disposition"]
    texto = r.text
    assert texto.startswith("BEGIN:VCALENDAR\r\n") and texto.endswith("END:VCALENDAR\r\n")
    assert "DTSTART;VALUE=DATE:20990331" in texto and "20200331" not in texto  # el vencido no se agenda
    assert texto.count("BEGIN:VALARM") == 2 and "TRIGGER:-P30D" in texto
    assert all(len(l.encode("utf-8")) <= 75 for l in texto.split("\r\n"))


def test_ics_escapa_y_pliega_textos_largos():
    t = ics.generar([{"clave": "x", "fecha": "2099-01-01", "titulo": "Vence; algo, con \\ raro " + "ñ" * 60}],
                    hoy=date(2026, 1, 1))
    assert "Vence\\; algo\\, con \\\\ raro" in t.replace("\r\n ", "")
    assert all(len(l.encode("utf-8")) <= 75 for l in t.split("\r\n"))


# ---------------------------------------------------------------- recordatorios
def _vence_en(cliente, dias):
    fecha = date.fromordinal(date.today().toordinal() + dias).isoformat()
    r = subir(cliente, f"soap_{dias}.pdf", pdf_minimo([f"PATENTE: RECO11 TIPO: SOAP VENCE: {fecha}"]))
    assert confirmar(cliente, r).status_code == 201


@pytest.mark.parametrize("dias, esperado", [(40, None), (30, "vence en 30 dias"), (10, "vence en 10 dias"),
                                            (1, "vence en 1 dia "), (0, "VENCE HOY"), (-3, "VENCIDO")])
def test_umbrales_de_aviso(cliente, dias, esperado):
    _vence_en(cliente, dias)
    avisos = [a["texto"] for a in recordatorios.pendientes() if "RECO11" in a["texto"]]
    assert (avisos == []) if esperado is None else (esperado in avisos[0])


def test_cada_aviso_se_envia_una_sola_vez_a_la_bandeja(cliente):
    _vence_en(cliente, 10)
    primero = cliente.post("/recordatorios/ejecutar").json()
    assert primero["canal"] == "bandeja" and any("RECO11" in a for a in primero["avisos"])
    assert cliente.post("/recordatorios/ejecutar").json()["enviados"] == 0
    assert any("RECO11" in a for a in cliente.get("/recordatorios/bandeja").json()[0]["avisos"])
    assert cliente.get("/historial").json()[0]["accion"] == "recordatorios_enviados"


def test_resumen_semanal_solo_los_lunes():
    lunes, martes = date(2026, 12, 14), date(2026, 12, 15)
    assert any(a["clave"].startswith("semanal|") for a in recordatorios.pendientes(lunes))
    assert not any(a["clave"].startswith("semanal|") for a in recordatorios.pendientes(martes))


class SmtpFalso:
    """Servidor SMTP de mentira: guarda lo que se le pide en vez de enviar."""
    registro = []

    def __init__(self, host, puerto, timeout=None, context=None):
        SmtpFalso.registro.append(("conectar", host, puerto))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        SmtpFalso.registro.append(("starttls",))

    def login(self, usuario, clave):
        SmtpFalso.registro.append(("login", usuario))

    def send_message(self, msg):
        SmtpFalso.registro.append(("enviar", msg))


def configurar_correo(monkeypatch):
    SmtpFalso.registro = []
    monkeypatch.setenv("SMTP_HOST", "smtp.ejemplo.cl")
    monkeypatch.setenv("SMTP_USUARIO", "flota@ejemplo.cl")
    monkeypatch.setenv("SMTP_CLAVE", "clave-de-aplicacion")
    monkeypatch.setenv("AVISOS_CORREO_PARA", "duena@ejemplo.cl, encargado@ejemplo.cl")
    monkeypatch.setattr(recordatorios.smtplib, "SMTP", SmtpFalso)


def test_los_avisos_llegan_en_un_solo_correo(cliente, monkeypatch):
    configurar_correo(monkeypatch)
    cliente.put("/vehiculos/ABCD12/mantencion", json={"km_actual": 59500, "ultima_km": 50000, "cada_km": 10000})
    r = cliente.post("/recordatorios/ejecutar").json()
    assert r["canal"] == "correo" and r["enviados"] == 2
    pasos = [p[0] for p in SmtpFalso.registro]
    assert pasos == ["conectar", "starttls", "login", "enviar"]  # TLS antes de mandar la clave
    assert SmtpFalso.registro[0][1:] == ("smtp.ejemplo.cl", 587)
    msg = SmtpFalso.registro[-1][1]
    assert msg["To"] == "duena@ejemplo.cl, encargado@ejemplo.cl" and msg["From"] == "flota@ejemplo.cl"
    assert msg["Subject"] == "FLOTAPP: 2 avisos de vencimiento (1 vencido)"
    cuerpo = msg.get_content()
    assert "VENCIDO: Permiso de circulacion de ABCD12" in cuerpo and "Mantencion de ABCD12: faltan 500 km" in cuerpo
    assert not recordatorios.bandeja()  # con correo configurado no se usa la bandeja
    assert cliente.post("/recordatorios/ejecutar").json()["enviados"] == 0  # no se repiten


def test_correo_sin_destinatarios_usa_la_bandeja(cliente, monkeypatch):
    configurar_correo(monkeypatch)
    monkeypatch.delenv("AVISOS_CORREO_PARA")
    assert cliente.post("/recordatorios/ejecutar").json()["canal"] == "bandeja" and not SmtpFalso.registro


def test_correo_con_ssl_en_el_puerto_465(monkeypatch):
    configurar_correo(monkeypatch)
    monkeypatch.setenv("SMTP_SEGURIDAD", "ssl")
    cfg = recordatorios.config_correo()
    assert cfg["puerto"] == 465 and cfg["seguridad"] == "ssl"


def test_el_proceso_programado_corre_una_vez_sin_sesion(capsys):
    assert recordatorios.main([]) == 0
    assert "enviados=" in capsys.readouterr().out


# ---------------------------------------------------------------- historial
def test_historial_registra_quien_hizo_cada_cambio(cliente, sesiones):
    r = subir(cliente, "permiso_efgh34.pdf")
    confirmar(cliente, r)
    acciones = [(h["usuario"], h["accion"]) for h in cliente.get("/historial").json()]
    assert ("admin", "documento_registrado") in acciones and ("admin", "documento_leido") in acciones
    assert any(a == "usuario_creado" for _, a in acciones)


# ---------------------------------------------------------------- asistente sobre la flota propia
@pytest.mark.parametrize("pregunta, propia", [
    ("¿Qué documentos tengo vencidos?", True), ("¿Cuándo vence el SOAP de abcd12?", True),
    ("¿Cómo está mi flota?", True), ("¿Desde cuándo rige el SOAP anual?", False),
    ("¿Cuándo vence el padrón?", False), ("When does the permit expire?", False)])
def test_distingue_preguntas_sobre_la_flota_propia(pregunta, propia):
    assert logica.es_pregunta_propia(pregunta) is propia


def test_el_asistente_responde_sobre_la_flota_con_su_fuente(cliente):
    r = cliente.post("/consultas", json={"pregunta": "¿Qué documentos tengo vencidos?"})
    j = r.json()
    assert r.status_code == 200 and j["fuentes"] == ["mi_flota.md"]
    assert "Permiso de circulacion de la patente ABCD12" in j["respuesta"] and "2020-03-31" in j["respuesta"]


def test_una_pregunta_general_no_mezcla_datos_de_la_flota(cliente):
    j = cliente.post("/consultas", json={"pregunta": "¿Desde cuándo rige el SOAP anual?"}).json()
    assert "mi_flota.md" not in j["fuentes"] and "ABCD12" not in j["respuesta"]


def test_respuesta_de_gemini_en_varias_partes_se_une_completa():
    import consumir_gemini
    datos = {"candidates": [{"content": {"parts": [{"text": "pensando", "thought": True},
                                                   {"text": "El padron no vence. "}, {"text": "Por eso no se avisa."}]}}]}
    assert consumir_gemini.extraer_texto(datos) == "El padron no vence. Por eso no se avisa."
