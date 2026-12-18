"""Historial de cambios: quien hizo que y cuando (data/auditoria.jsonl, solo se agrega).

Guarda datos del negocio (patente, tipo, fechas) porque son los que hay que poder auditar; nunca claves,
tokens, preguntas ni el contenido de los documentos.
"""
from datetime import datetime

from servicio import almacen, config

ARCHIVO = "auditoria.jsonl"
PROHIBIDAS = {"clave", "token", "pregunta", "contenido"}


def registrar(quien, accion, **detalle):
    detalle = {k: v for k, v in detalle.items() if k not in PROHIBIDAS and v is not None}
    almacen.anexar_jsonl(config.ruta(ARCHIVO), {
        "fecha": datetime.now().isoformat(timespec="seconds"), "usuario": quien, "accion": accion,
        "detalle": detalle})


def listar(limite=100):
    return list(reversed(almacen.leer_jsonl(config.ruta(ARCHIVO), ultimos=limite)))
