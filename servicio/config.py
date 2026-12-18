"""Configuracion del servicio HTTP. Se lee del entorno en cada uso, nunca al importar.

Variables (todas opcionales; ver .env.example):
    FLOTAPP_MODO           simulado | real. Sin definir: real si hay GEMINI_API_KEY, si no simulado.
    GEMINI_API_KEY         llave de la API de Gemini (secreto: solo por entorno, nunca en la imagen).
    FLOTAPP_DATOS          archivo JSON con los documentos de vehiculos. Su carpeta guarda tambien
                           usuarios, borradores, licencias, mantenciones, archivos originales, historial y avisos.
    FLOTAPP_SUPERVISION    archivo SQLite donde quedan las aprobaciones pendientes.
    FLOTAPP_ADMIN_USUARIO  usuario dueno que se crea si todavia no hay usuarios (por omision "admin").
    FLOTAPP_ADMIN_CLAVE    su clave (secreto). Sin ella y sin usuarios, nadie puede entrar: ver README.
    SMTP_HOST              servidor de correo (p. ej. smtp.gmail.com). Sin el, los avisos van a la bandeja local.
    SMTP_PUERTO            587 por omision (465 con SMTP_SEGURIDAD=ssl).
    SMTP_SEGURIDAD         starttls (omision), ssl o ninguna (solo para un servidor de pruebas local).
    SMTP_USUARIO           cuenta con la que se inicia sesion en el servidor de correo.
    SMTP_CLAVE             clave de esa cuenta (secreto; en Gmail, una "contrasena de aplicacion").
    SMTP_REMITENTE         direccion "De:" (por omision, SMTP_USUARIO).
    AVISOS_CORREO_PARA     destinatarios de los avisos, separados por coma.
    FLOTAPP_SESION_HORAS   duracion de una sesion (por omision 12).
"""
import os

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MAX_PREGUNTA = 500
MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB (PDF o foto)
MAX_LOTE = 20  # archivos por subida en masa: cada uno es una lectura del modelo (tiempo y cuota)
AVISO_KM = 1000  # una mantencion queda POR VENCER cuando faltan 1.000 km o menos
UMBRALES_AVISO = (30, 15, 1)  # dias antes del vencimiento en que se envia un recordatorio


def ruta_datos():
    return os.getenv("FLOTAPP_DATOS") or os.path.join(RAIZ, "data", "flotapp.json")


def carpeta_datos():
    return os.path.dirname(os.path.abspath(ruta_datos()))


def ruta(nombre):
    """Archivo auxiliar junto a los datos (usuarios.json, borradores.json, auditoria.jsonl, ...)."""
    return os.path.join(carpeta_datos(), nombre)


def ruta_supervision():
    return os.getenv("FLOTAPP_SUPERVISION") or os.path.join(RAIZ, "data", "supervision.sqlite")


def horas_sesion():
    try:
        return max(1, int(os.getenv("FLOTAPP_SESION_HORAS", "12")))
    except ValueError:
        return 12
