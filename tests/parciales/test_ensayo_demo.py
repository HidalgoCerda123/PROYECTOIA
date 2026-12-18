"""Prueba parcial de ensayo_demo.py: los 7 pasos de la demo, ejecutados dentro del proceso (sin uvicorn)."""
import os
import secrets
import shutil
import sys

import pytest
from fastapi.testclient import TestClient

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, RAIZ)

import ensayo_demo  # noqa: E402
from casos import abrir_sesiones  # noqa: E402
from servicio.main import app  # noqa: E402

import consumir_gemini  # noqa: E402,I001  (despues de servicio: su __init__ agrega src/ al path)


@pytest.fixture
def cliente_demo(tmp_path, monkeypatch):
    """Mismo entorno que Servidor() de ensayo_demo.py, pero en memoria: datos de demo propios y sin correo."""
    datos = tmp_path / "flotapp.json"
    shutil.copy(os.path.join(RAIZ, "tests", "datos_demo.json"), datos)
    monkeypatch.setenv("FLOTAPP_MODO", "simulado")
    monkeypatch.setenv("FLOTAPP_DATOS", str(datos))
    monkeypatch.setenv("FLOTAPP_SUPERVISION", str(tmp_path / "supervision.sqlite"))
    monkeypatch.setenv("FLOTAPP_ADMIN_USUARIO", "admin")
    monkeypatch.setenv("FLOTAPP_ADMIN_CLAVE", secrets.token_urlsafe(16))
    cliente = TestClient(app, raise_server_exceptions=False)
    return cliente, abrir_sesiones(cliente)


def test_la_demo_tiene_7_pasos_en_orden_y_cabe_en_2_minutos():
    assert [p["id"] for p in ensayo_demo.PASOS] == [f"PASO-{i}" for i in range(1, 8)]
    assert all(p["titulo"] and p["decir"] and p["peticiones"] for p in ensayo_demo.PASOS)
    assert {p["servidor"] for p in ensayo_demo.PASOS} == {"simulado", "sin_llave"}
    assert ensayo_demo.PRESUPUESTO_S == 120  # el bloque Demo del guion dura 2 minutos


@pytest.mark.parametrize("paso", ensayo_demo.PASOS, ids=[p["id"] for p in ensayo_demo.PASOS])
def test_cada_paso_de_la_demo_cumple(paso, cliente_demo, monkeypatch):
    cliente, sesiones = cliente_demo
    if paso["servidor"] == "sin_llave":  # PASO-7: modo real sin llave
        monkeypatch.setenv("FLOTAPP_MODO", "real")
        monkeypatch.setattr(consumir_gemini, "API_KEY", None)
    ok, filas, _ = ensayo_demo.ejecutar_paso(paso, cliente, sesiones)
    fallidas = [(f["peticion"], f["esperado"], f["obtenido"]) for f in filas if not f["cumple"]]
    assert ok, f"{paso['id']}: {fallidas}"


def test_el_respaldo_marca_lo_que_no_cumple(tmp_path, monkeypatch):
    destino = tmp_path / "respaldo.md"
    monkeypatch.setattr(ensayo_demo, "RESPALDO", str(destino))
    fila = {"peticion": "GET /salud", "cuerpo": None, "esperado": 200, "obtenido": 500, "respuesta": "x" * 500,
            "cumple": False}
    ensayo_demo.escribir_respaldo([(ensayo_demo.PASOS[0], False, [fila], 12.0)], 1000)
    texto = destino.read_text("utf-8")
    assert "PASO-1" in texto and "NO CUMPLE" in texto and "…" in texto  # respuesta larga recortada
