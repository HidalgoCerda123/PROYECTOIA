"""API HTTP de FLOTAPP.

Ejecutar desde la raiz del repo, con el entorno activo:   uvicorn servicio.main:app
Documentacion interactiva: /docs
"""
import time
import uuid

from fastapi import Body, FastAPI, File, Path, Request, Response, UploadFile

import servicio_rag
from servicio import config, errores, logica
from servicio.esquemas import (PATRON_APROBACION, PATRON_PATENTE, ConsultaEntrada, ConsultaSalida,
                               DecisionEntrada, DecisionSalida, DocumentosPatente, ErrorSalida,
                               PropuestaSalida, RegistroSalida, ResumenSalida, Salud)

app = FastAPI(
    title="FLOTAPP API",
    description=("Alertas de documentos obligatorios de vehiculos (permiso de circulacion, padron, "
                 "revision tecnica y SOAP): sube PDF, revisa vencimientos, pregunta con cita de fuente y "
                 "aprueba cambios de fecha."),
    version="0.3.0",
)
errores.registrar(app)
servicio_rag.configurar_logging(archivo=False, propagar=True)  # JSON por consola: lo recoge docker logs


def _err(estado, descripcion):
    return {estado: {"model": ErrorSalida, "description": descripcion}}


E422 = _err(422, "Entrada invalida (campo faltante, vacio, muy largo, de tipo equivocado o con formato incorrecto).")
E500 = _err(500, "Error interno; el detalle solo queda en los registros del servidor.")
E503 = _err(503, "El modelo de IA no esta disponible (modo real sin llave, o la API no respondio).")


@app.middleware("http")
async def trazar(request: Request, call_next):
    """Un trace_id por peticion: va en la cabecera X-Trace-Id y en cada linea de log de esa peticion."""
    token = servicio_rag.TRACE_ID.set(uuid.uuid4().hex[:12])
    inicio = time.perf_counter()
    try:
        respuesta = await call_next(request)
        ruta = getattr(request.scope.get("route"), "path", "desconocida")  # plantilla, sin la patente
        servicio_rag.evento("peticion_http", metodo=request.method, ruta=ruta, estado=respuesta.status_code,
                            ms=round((time.perf_counter() - inicio) * 1000))
        respuesta.headers["X-Trace-Id"] = servicio_rag.TRACE_ID.get()
        return respuesta
    finally:
        servicio_rag.TRACE_ID.reset(token)


@app.get("/salud", response_model=Salud, summary="Estado del servicio y modelo activo")
def salud():
    return logica.salud()


@app.post("/consultas", response_model=ConsultaSalida, summary="Preguntar sobre los documentos (RAG con cita)",
          responses={**E422, **E500, **E503})
def consultar(entrada: ConsultaEntrada):
    return logica.consultar(entrada.pregunta)


@app.get("/resumen", response_model=ResumenSalida, summary="Vencimientos de toda la flota", responses=E500)
def resumen():
    return logica.resumen()


@app.get("/documentos/{patente}", response_model=DocumentosPatente, summary="Documentos y vencimientos de una patente",
         responses={**_err(404, "No hay documentos registrados para esa patente."), **E422, **E500})
def documentos(patente: str = Path(pattern=PATRON_PATENTE, examples=["TRGJ62"],
                                   description="Patente chilena sin puntos ni guion (mayusculas o minusculas).")):
    return logica.documentos_de(patente.upper())


@app.post("/documentos", response_model=RegistroSalida, status_code=201, summary="Subir un PDF y registrarlo",
          responses={200: {"model": RegistroSalida, "description": "Ese mismo PDF ya estaba registrado."},
                     **_err(409, "El PDF cambia una fecha ya registrada: queda en pausa hasta que una persona decida "
                                 "en /aprobaciones/{id}."),
                     **_err(413, "El PDF supera el tamano maximo."),
                     **_err(422, "No es un PDF, no se pudo leer o falta el archivo."), **E500, **E503})
def subir(response: Response, archivo: UploadFile = File(description="Documento del vehiculo en PDF.")):
    contenido = archivo.file.read(config.MAX_PDF_BYTES + 1)
    cuerpo, estado = logica.subir_documento(archivo.filename, contenido)
    response.status_code = estado
    return cuerpo


ID_APROBACION = Path(pattern=PATRON_APROBACION, description="Id que entrego el 409 de POST /documentos.")


@app.get("/aprobaciones/{id_aprobacion}", response_model=PropuestaSalida, summary="Ver un cambio en pausa",
         responses={**_err(404, "No existe o ya se decidio."), **E422})
def ver_aprobacion(id_aprobacion: str = ID_APROBACION):
    return logica.ver_aprobacion(id_aprobacion)


@app.post("/aprobaciones/{id_aprobacion}", response_model=DecisionSalida, summary="Aprobar o rechazar un cambio en pausa",
          responses={**_err(404, "No existe o ya se decidio."), **E422, **E500})
def decidir(id_aprobacion: str = ID_APROBACION, entrada: DecisionEntrada = Body()):
    return logica.decidir(id_aprobacion, entrada.aprobar)
