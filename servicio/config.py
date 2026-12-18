"""Configuracion del servicio HTTP. Se lee del entorno en cada uso, nunca al importar.

Variables (todas opcionales; ver .env.example):
    FLOTAPP_MODO          simulado | real. Sin definir: real si hay GEMINI_API_KEY, si no simulado.
    GEMINI_API_KEY        llave de la API de Gemini (secreto: solo por entorno, nunca en la imagen).
    FLOTAPP_DATOS         archivo JSON con los documentos registrados.
    FLOTAPP_SUPERVISION   archivo SQLite donde quedan las aprobaciones pendientes.
"""
import os

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MAX_PREGUNTA = 500
MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB


def ruta_datos():
    return os.getenv("FLOTAPP_DATOS") or os.path.join(RAIZ, "data", "flotapp.json")


def ruta_supervision():
    return os.getenv("FLOTAPP_SUPERVISION") or os.path.join(RAIZ, "data", "supervision.sqlite")
