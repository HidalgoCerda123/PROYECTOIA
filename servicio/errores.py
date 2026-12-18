"""Formato de error unico {codigo, mensaje[, datos]} para todo el servicio.

Privacidad (igual que en los logs del Gate 2): ni el cuerpo recibido ni el detalle interno salen en
la respuesta. El tipo de un error 500 queda solo en los registros del servidor.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

import servicio_rag
from servicio.logica import ErrorServicio

CODIGOS_HTTP = {400: "solicitud_invalida", 404: "no_encontrado", 405: "metodo_no_permitido"}
MENSAJES_HTTP = {400: "El cuerpo de la solicitud no se pudo leer.", 404: "El recurso pedido no existe.",
                 405: "Metodo no permitido para esta ruta."}


def respuesta_error(estado, codigo, mensaje, datos=None):
    contenido = {"codigo": codigo, "mensaje": mensaje}
    if datos is not None:
        contenido["datos"] = datos
    return JSONResponse(status_code=estado, content=contenido)


def _describir(error):
    """'pregunta: String should have at least 1 character' (sin el valor recibido)."""
    ubicacion = ".".join(str(p) for p in error["loc"] if p not in ("body", "path", "query"))
    return f"{ubicacion or 'cuerpo'}: {error['msg']}"


def registrar(app: FastAPI):
    @app.exception_handler(RequestValidationError)
    async def entrada_invalida(request: Request, exc: RequestValidationError):
        return respuesta_error(422, "entrada_invalida", "; ".join(_describir(e) for e in exc.errors()))

    @app.exception_handler(ErrorServicio)
    async def error_servicio(request: Request, exc: ErrorServicio):
        return respuesta_error(exc.estado, exc.codigo, exc.mensaje, exc.datos)

    @app.exception_handler(StarletteHTTPException)
    async def error_http(request: Request, exc: StarletteHTTPException):
        return respuesta_error(exc.status_code, CODIGOS_HTTP.get(exc.status_code, "error_http"),
                               MENSAJES_HTTP.get(exc.status_code, "La solicitud no se pudo procesar."))

    @app.exception_handler(Exception)
    async def error_interno(request: Request, exc: Exception):
        servicio_rag.evento("error_interno", logging.ERROR, tipo=type(exc).__name__)
        return respuesta_error(500, "error_interno", "Ocurrio un error interno. Intenta de nuevo mas tarde.")
