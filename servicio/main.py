"""API HTTP de FLOTAPP.

Ejecutar desde la raiz del repo, con el entorno activo:   uvicorn servicio.main:app
Documentacion interactiva: /docs (boton "Authorize" con el token de POST /sesiones)
"""
import time
import uuid
from typing import List, Optional

from fastapi import Body, Depends, FastAPI, File, Path, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import servicio_rag
from servicio import auditoria, config, errores, logica, recordatorios, usuarios
from servicio.fallas import DatoInvalido
from servicio.esquemas import (PATRON_APROBACION, PATRON_CONDUCTOR, PATRON_ID, PATRON_PATENTE, BorradorSalida,
                               ConfiguracionInicial, ConfirmacionEntrada, ConsultaEntrada, ConsultaSalida,
                               DecisionEntrada, DecisionSalida, DuenoInicialEntrada, DescarteSalida, DocumentosPatente, EntradaBandeja, EntradaHistorial,
                               ErrorSalida, LoteSalida, MantencionEntrada, MantencionRegistrada, MetricasLectura,
                               PendientesSalida, PropuestaSalida, RecordatoriosSalida, ResumenSalida, Salud,
                               SesionEntrada, SesionSalida, SubidaSalida, SugerenciasSalida, TipoVehiculo,
                               UsuarioActual, UsuarioEntrada, UsuarioSalida)

app = FastAPI(
    title="FLOTAPP API",
    description=("Control de documentos de vehiculos y conductores (permiso de circulacion, padron, revision "
                 "tecnica, SOAP, certificado de gases, seguro y licencia de conducir): sube un PDF o una foto, "
                 "revisa lo que leyo el modelo, recibe recordatorios, pregunta con cita de fuente y aprueba "
                 "cambios de fecha. Inicia sesion en POST /sesiones."),
    version="0.4.0",
)
errores.registrar(app)
servicio_rag.configurar_logging(archivo=False, propagar=True)  # JSON por consola: lo recoge docker logs
_bearer = HTTPBearer(auto_error=False, description="Token de POST /sesiones")


@app.on_event("startup")
def _revisar_usuarios():
    """Crea el dueno inicial desde el entorno y avisa en el log si nadie podra entrar."""
    import logging
    if not usuarios.listar():
        servicio_rag.evento("sin_usuarios", logging.WARNING,
                            ayuda="abre la pagina y crea la cuenta del dueno, o define FLOTAPP_ADMIN_CLAVE")


def _err(estado, descripcion):
    return {estado: {"model": ErrorSalida, "description": descripcion}}


E401 = _err(401, "Falta iniciar sesion o la sesion expiro.")
E403 = _err(403, "Tu rol no permite esta accion (solo el dueno).")
E404 = _err(404, "No existe.")
E422 = _err(422, "Entrada invalida (campo faltante, vacio, muy largo, de tipo equivocado o con formato incorrecto).")
E500 = _err(500, "Error interno; el detalle solo queda en los registros del servidor.")
E503 = _err(503, "El modelo de IA no esta disponible (modo real sin llave, o la API no respondio).")
AUT = {**E401, **E500}


def sesion_actual(cred: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)):
    return usuarios.sesion(f"Bearer {cred.credentials}" if cred else None)


def solo_dueno(actual=Depends(sesion_actual)):
    usuarios.exigir_rol(actual, "dueno")
    return actual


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


# ---------------------------------------------------------------- publico
@app.get("/salud", response_model=Salud, summary="Estado del servicio y modelo activo (sin sesion)", tags=["servicio"])
def salud():
    return logica.salud()


@app.post("/sesiones", response_model=SesionSalida, summary="Iniciar sesion", tags=["sesiones"],
          responses={**_err(401, "Usuario o clave incorrectos."), **_err(429, "Demasiados intentos fallidos."), **E422})
def iniciar_sesion(entrada: SesionEntrada):
    return usuarios.iniciar_sesion(entrada.usuario, entrada.clave)


@app.get("/configuracion-inicial", response_model=ConfiguracionInicial, tags=["sesiones"],
         summary="¿Falta crear el primer dueño? (sin sesion)")
def configuracion_inicial():
    return {"pendiente": usuarios.configuracion_pendiente()}


@app.post("/configuracion-inicial", response_model=SesionSalida, status_code=201, tags=["sesiones"],
          summary="Primer uso: crear la cuenta del dueño y entrar (solo si no hay ningun usuario)",
          responses={**_err(409, "Ya hay usuarios: hay que iniciar sesion."), **E422})
def crear_dueno_inicial(entrada: DuenoInicialEntrada):
    return usuarios.crear_dueno_inicial(entrada.usuario, entrada.clave)


# ---------------------------------------------------------------- sesion
@app.get("/sesiones/actual", response_model=UsuarioActual, summary="Quien soy", tags=["sesiones"], responses=AUT)
def quien_soy(actual=Depends(sesion_actual)):
    return actual


@app.delete("/sesiones/actual", status_code=204, summary="Cerrar sesion", tags=["sesiones"], responses=AUT)
def cerrar_sesion(actual=Depends(sesion_actual)):
    usuarios.cerrar_sesion(actual["token"])
    return Response(status_code=204)


@app.get("/usuarios", response_model=List[UsuarioSalida], summary="Usuarios y roles", tags=["sesiones"],
         responses={**AUT, **E403})
def listar_usuarios(actual=Depends(solo_dueno)):
    return usuarios.listar()


@app.post("/usuarios", response_model=UsuarioSalida, status_code=201, summary="Crear usuario", tags=["sesiones"],
          responses={**AUT, **E403, **_err(409, "Ese usuario ya existe."), **E422})
def crear_usuario(entrada: UsuarioEntrada, actual=Depends(solo_dueno)):
    usuarios.crear(entrada.usuario, entrada.clave, entrada.rol, por=actual["usuario"])
    return next(u for u in usuarios.listar() if u["usuario"] == entrada.usuario)


@app.get("/historial", response_model=List[EntradaHistorial], summary="Quien cambio que y cuando", tags=["sesiones"],
         responses={**AUT, **E403})
def historial(limite: int = Query(100, ge=1, le=1000), actual=Depends(solo_dueno)):
    return auditoria.listar(limite)


# ---------------------------------------------------------------- consultas
@app.post("/consultas", response_model=ConsultaSalida, summary="Preguntar sobre los documentos (RAG con cita)",
          tags=["consultas"], responses={**AUT, **E422, **E503})
def consultar(entrada: ConsultaEntrada, actual=Depends(sesion_actual)):
    return logica.consultar(entrada.pregunta)


# ---------------------------------------------------------------- flota
@app.get("/resumen", response_model=ResumenSalida, summary="Vencimientos de toda la flota y conductores",
         tags=["flota"], responses=AUT)
def resumen(actual=Depends(sesion_actual)):
    return logica.resumen()


PATENTE = Path(pattern=PATRON_PATENTE, examples=["TRGJ62"],
               description="Patente chilena sin puntos ni guion (mayusculas o minusculas).")


@app.get("/documentos/{patente}", response_model=DocumentosPatente, summary="Documentos y mantencion de una patente",
         tags=["flota"], responses={**AUT, **_err(404, "No hay nada registrado para esa patente."), **E422})
def documentos(patente: str = PATENTE, actual=Depends(sesion_actual)):
    return logica.documentos_de(patente.upper())


@app.get("/documentos/{patente}/archivo", summary="Descargar el PDF o foto original", tags=["flota"],
         response_class=FileResponse, responses={**AUT, **_err(404, "Sin ese documento o sin archivo guardado."), **E422})
def descargar(patente: str = PATENTE, tipo: TipoVehiculo = Query(description="Tipo de documento."),
              actual=Depends(sesion_actual)):
    ruta, mime, nombre = logica.archivo_de(patente.upper(), tipo)
    return FileResponse(ruta, media_type=mime, filename=nombre)


@app.put("/vehiculos/{patente}/mantencion", response_model=MantencionRegistrada, tags=["flota"],
         summary="Registrar kilometraje y plan de mantencion", responses={**AUT, **E422})
def mantencion(entrada: MantencionEntrada, patente: str = PATENTE, actual=Depends(sesion_actual)):
    return logica.registrar_mantencion(patente.upper(), entrada.km_actual, entrada.ultima_km, entrada.cada_km,
                                       actual["usuario"])


@app.get("/vehiculos/{patente}/sugerencias", response_model=SugerenciasSalida, tags=["flota"],
         summary="Fechas que fija la norma para esa patente (sin subir documentos)", responses={**AUT, **E422})
def sugerencias(patente: str = PATENTE, actual=Depends(sesion_actual)):
    return logica.sugerencias(patente.upper())


@app.get("/conductores/{id_conductor}/archivo", summary="Descargar la licencia original", tags=["flota"],
         response_class=FileResponse, responses={**AUT, **E404, **E422})
def descargar_licencia(id_conductor: str = Path(pattern=PATRON_CONDUCTOR), actual=Depends(sesion_actual)):
    ruta, mime, nombre = logica.archivo_de_conductor(id_conductor)
    return FileResponse(ruta, media_type=mime, filename=nombre)


@app.get("/calendario.ics", summary="Vencimientos futuros como calendario (Google, Outlook, telefono)", tags=["flota"],
         response_class=Response, responses={200: {"content": {"text/calendar": {}}}, **AUT, **E404, **E422})
def calendario(patente: Optional[str] = Query(None, pattern=PATRON_PATENTE), actual=Depends(sesion_actual)):
    texto = logica.calendario(patente.upper() if patente else None)
    nombre = f"flotapp_{patente.upper()}.ics" if patente else "flotapp.ics"
    return Response(texto, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


# ---------------------------------------------------------------- documentos: subir, revisar, confirmar
@app.post("/documentos", response_model=SubidaSalida, status_code=202, tags=["documentos"],
          summary="Subir un PDF o foto: el modelo lo lee y queda como borrador para revisar",
          responses={200: {"model": SubidaSalida, "description": "Ese mismo archivo ya estaba registrado."},
                     **AUT, **_err(413, "El archivo supera el tamano maximo."),
                     **_err(422, "No es PDF/JPG/PNG, no se pudo leer o falta el archivo."), **E503})
def subir(response: Response, archivo: UploadFile = File(description="Documento en PDF, JPG o PNG."),
          actual=Depends(sesion_actual)):
    contenido = archivo.file.read(config.MAX_PDF_BYTES + 1)
    cuerpo, estado = logica.subir_documento(archivo.filename, contenido, actual["usuario"])
    response.status_code = estado
    return cuerpo


@app.post("/documentos/lote", response_model=LoteSalida, tags=["documentos"],
          summary="Subir varios PDF o fotos a la vez: cada uno se lee, se asigna a su patente y queda como borrador",
          responses={**AUT, **_err(422, "Sin archivos o mas de los permitidos por vez.")})
def subir_lote(archivos: List[UploadFile] = File(description="Hasta 20 documentos en PDF, JPG o PNG."),
               actual=Depends(sesion_actual)):
    if len(archivos) > config.MAX_LOTE:  # antes de leer ningun archivo
        raise DatoInvalido(f"Se pueden subir hasta {config.MAX_LOTE} archivos por vez.")
    contenidos = [(a.filename, a.file.read(config.MAX_PDF_BYTES + 1)) for a in archivos]
    return logica.subir_lote(contenidos, actual["usuario"])


ID_BORRADOR = Path(pattern=PATRON_ID, description="Id que entrego POST /documentos.")


@app.get("/borradores", response_model=List[BorradorSalida], summary="Documentos leidos pendientes de revisar",
         tags=["documentos"], responses=AUT)
def borradores(actual=Depends(sesion_actual)):
    return logica.listar_borradores()


@app.get("/borradores/{id_borrador}", response_model=BorradorSalida, summary="Ver un borrador", tags=["documentos"],
         responses={**AUT, **E404, **E422})
def ver_borrador(id_borrador: str = ID_BORRADOR, actual=Depends(sesion_actual)):
    return logica.ver_borrador(id_borrador)


@app.post("/borradores/{id_borrador}/confirmar", response_model=SubidaSalida, status_code=201, tags=["documentos"],
          summary="Confirmar (y corregir) lo que leyo el modelo",
          responses={**AUT, **E404, **E422,
                     **_err(409, "Cambia una fecha ya registrada: queda en pausa hasta que el dueno decida en "
                                 "/aprobaciones/{id}.")})
def confirmar(id_borrador: str = ID_BORRADOR, entrada: ConfirmacionEntrada = Body(default=ConfirmacionEntrada()),
              actual=Depends(sesion_actual)):
    cuerpo, estado = logica.confirmar_borrador(id_borrador, entrada.correcciones(), actual["usuario"])
    return cuerpo


@app.delete("/borradores/{id_borrador}", response_model=DescarteSalida, summary="Descartar un borrador",
            tags=["documentos"], responses={**AUT, **E404, **E422})
def descartar(id_borrador: str = ID_BORRADOR, actual=Depends(sesion_actual)):
    return logica.descartar_borrador(id_borrador, actual["usuario"])


@app.get("/metricas/lectura", response_model=MetricasLectura, summary="Que tanto acierta el modelo al leer",
         tags=["documentos"], responses=AUT)
def metricas(actual=Depends(sesion_actual)):
    return logica.metricas_lectura()


# ---------------------------------------------------------------- aprobaciones (supervision humana)
ID_APROBACION = Path(pattern=PATRON_APROBACION, description="Id que entrego el 409 de la confirmacion.")


@app.get("/aprobaciones", response_model=List[PropuestaSalida], summary="Cambios de fecha esperando al dueno",
         tags=["aprobaciones"], responses=AUT)
def aprobaciones(actual=Depends(sesion_actual)):
    return logica.listar_aprobaciones()


@app.get("/aprobaciones/{id_aprobacion}", response_model=PropuestaSalida, summary="Ver un cambio en pausa",
         tags=["aprobaciones"], responses={**AUT, **_err(404, "No existe o ya se decidio."), **E422})
def ver_aprobacion(id_aprobacion: str = ID_APROBACION, actual=Depends(sesion_actual)):
    return logica.ver_aprobacion(id_aprobacion)


@app.post("/aprobaciones/{id_aprobacion}", response_model=DecisionSalida, summary="Aprobar o rechazar (solo el dueno)",
          tags=["aprobaciones"], responses={**AUT, **E403, **_err(404, "No existe o ya se decidio."), **E422})
def decidir(id_aprobacion: str = ID_APROBACION, entrada: DecisionEntrada = Body(), actual=Depends(solo_dueno)):
    return logica.decidir(id_aprobacion, entrada.aprobar, actual["usuario"])


# ---------------------------------------------------------------- recordatorios
@app.get("/recordatorios/pendientes", response_model=PendientesSalida, summary="Avisos que se enviarian hoy",
         tags=["recordatorios"], responses=AUT)
def avisos_pendientes(actual=Depends(sesion_actual)):
    return {"canal": recordatorios.canal(), "avisos": [a["texto"] for a in recordatorios.pendientes()]}


@app.post("/recordatorios/ejecutar", response_model=RecordatoriosSalida, summary="Enviar ahora los avisos pendientes",
          tags=["recordatorios"], responses={**AUT, **E403, **_err(503, "El servidor de correo no acepto el aviso.")})
def enviar_avisos(actual=Depends(solo_dueno)):
    return recordatorios.ejecutar(usuario=actual["usuario"])


@app.get("/recordatorios/bandeja", response_model=List[EntradaBandeja], summary="Avisos enviados a la bandeja local",
         tags=["recordatorios"], responses=AUT)
def bandeja(limite: int = Query(20, ge=1, le=200), actual=Depends(sesion_actual)):
    return recordatorios.bandeja(limite)
