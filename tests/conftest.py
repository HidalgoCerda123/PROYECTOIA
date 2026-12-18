"""Configuracion comun de las pruebas.

La app carga .env al importarse (src/consumir_gemini.py). Si el .env tiene credenciales de correo reales, una
prueba que ejecuta los recordatorios enviaria correos de verdad: aqui se quitan para TODAS las pruebas. Las que
prueban el correo usan un servidor SMTP falso y ponen su propia configuracion.
"""
import pytest

VARIABLES_CORREO = ("SMTP_HOST", "SMTP_PUERTO", "SMTP_SEGURIDAD", "SMTP_USUARIO", "SMTP_CLAVE", "SMTP_REMITENTE",
                    "AVISOS_CORREO_PARA")


@pytest.fixture(autouse=True)
def sin_correo_real(monkeypatch):
    for var in VARIABLES_CORREO:
        monkeypatch.delenv(var, raising=False)
