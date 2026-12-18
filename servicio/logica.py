"""Logica del servicio: une la API HTTP con el RAG, los datos de la flota y la supervision humana.

Todo error esperado es un ErrorServicio con su estado HTTP y su codigo; errores.py los traduce.
"""
import base64
import hashlib
import json
import os
import re
import uuid
from collections import Counter
from functools import lru_cache

from langgraph.types import Command

import consumir_gemini as gemini
import miniapp
import servicio_rag
import supervision
from servicio import config


# ---------------------------------------------------------------- errores esperados
class ErrorServicio(Exception):
    estado = 500
    codigo = "error_interno"

    def __init__(self, mensaje, datos=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.datos = datos


class NoEncontrado(ErrorServicio):
    estado, codigo = 404, "no_encontrado"


class RequiereAprobacion(ErrorServicio):
    estado, codigo = 409, "requiere_aprobacion"


class ArchivoMuyGrande(ErrorServicio):
    estado, codigo = 413, "archivo_muy_grande"


class ArchivoInvalido(ErrorServicio):
    estado, codigo = 422, "archivo_invalido"


class DocumentoIlegible(ErrorServicio):
    estado, codigo = 422, "documento_ilegible"


class ModeloNoDisponible(ErrorServicio):
    estado, codigo = 503, "modelo_no_disponible"


# ---------------------------------------------------------------- modelo
def modo():
    return servicio_rag.elegir_modo()


def exigir_modelo():
    """Con FLOTAPP_MODO=real y sin llave, la falla se ve (503) en vez de responder con datos inventados."""
    if modo() == "real" and not gemini.API_KEY:
        raise ModeloNoDisponible("El modelo real no esta configurado: falta GEMINI_API_KEY.")


@lru_cache(maxsize=2)
def _rag(modo_rag):
    s = servicio_rag.ServicioRAG(modo=modo_rag)
    s.sincronizar_indice()
    return s


def salud():
    return {"estado": "ok", "modelo_activo": modo()}


def consultar(pregunta):
    exigir_modelo()
    m = modo()
    r = _rag(m).consultar(pregunta)
    if r.metricas.get("error"):
        raise ModeloNoDisponible("No se pudo generar la respuesta en este momento. Intenta de nuevo en unos minutos.")
    return {"respuesta": r.respuesta, "fuentes": r.fuentes, "trace_id": r.trace_id, "modelo_activo": m}


# ---------------------------------------------------------------- datos de la flota
def _datos():
    miniapp.RUTA_DATOS = config.ruta_datos()
    return miniapp.cargar_datos()


def _documento(fila):
    _, tipo, vencimiento, dias, estado = fila
    return {"tipo": tipo, "vencimiento": vencimiento.isoformat() if vencimiento else None,
            "estado": estado, "dias": dias}


def documentos_de(patente):
    datos = _datos()
    if patente not in datos:
        raise NoEncontrado(f"No hay documentos registrados para la patente {patente}.")
    filas = miniapp.construir_resumen({patente: datos[patente]})
    return {"patente": patente, "documentos": [_documento(f) for f in filas]}


def resumen():
    filas = miniapp.construir_resumen(_datos())
    patentes = {}
    for fila in filas:
        patentes.setdefault(fila[0], []).append(_documento(fila))
    return {"patentes": [{"patente": p, "documentos": d} for p, d in patentes.items()],
            "totales": dict(Counter(f[4] for f in filas))}


# ---------------------------------------------------------------- lectura de PDF
# Modo simulado: los PDF de demostracion traen el texto "PATENTE: X TIPO: Y VENCE: AAAA-MM-DD" (o VENCE: SIN).
PATRON_SIMULADO = re.compile(r"PATENTE:\s*(\S+)\s+TIPO:\s*(.+?)\s+VENCE:\s*(\d{4}-\d{2}-\d{2}|SIN)")


def extraer_simulado(contenido):
    m = PATRON_SIMULADO.search(contenido.decode("latin-1"))
    if not m:
        raise DocumentoIlegible("No se encontraron la patente, el tipo y el vencimiento en el PDF.")
    patente, tipo, vence = m.groups()
    return json.dumps({"patente": patente, "tipo_documento": tipo,
                       "fecha_vencimiento": None if vence == "SIN" else vence})


def extraer(contenido):
    """Devuelve (patente, tipo, vencimiento) usando el mismo interpretar_documento que la CLI."""
    if modo() == "simulado":
        texto = extraer_simulado(contenido)
    else:
        exigir_modelo()
        url, body = miniapp.armar_peticion_pdf(base64.b64encode(contenido).decode("ascii"))
        try:
            texto = miniapp.consultar_gemini(url, body)
        except gemini.ErrorTransitorio:
            raise ModeloNoDisponible("El servicio de IA no respondio. Intenta de nuevo en unos minutos.")
    try:
        patente, tipo, vencimiento = miniapp.interpretar_documento(texto)
    except RuntimeError as error:
        raise DocumentoIlegible(str(error))
    # Hallazgo de la corrida real (caso I-11): ante un PDF sin datos, el modelo, obligado por el esquema JSON,
    # invento la patente "NULL". Una patente sin formato chileno no se registra: se pide revisar el PDF.
    if not miniapp.patente_valida(patente):
        raise DocumentoIlegible("La patente leida no tiene un formato chileno valido; revisa que el PDF sea legible.")
    return patente, tipo, vencimiento


def subir_documento(nombre, contenido):
    """Registra un PDF. Devuelve (cuerpo, estado_http). Un cambio de fecha queda en pausa (409)."""
    if len(contenido) > config.MAX_PDF_BYTES:
        raise ArchivoMuyGrande(f"El PDF supera el maximo de {config.MAX_PDF_BYTES // (1024 * 1024)} MB.")
    if not (nombre or "").lower().endswith(".pdf") or not contenido.startswith(b"%PDF"):
        raise ArchivoInvalido("El archivo debe ser un PDF.")

    sha = hashlib.sha256(contenido).hexdigest()
    datos = _datos()
    existente = miniapp.buscar_por_hash(datos, sha)
    if existente:  # el mismo PDF no vuelve a pagar una lectura del modelo
        patente, tipo, vencimiento = existente
        return {"patente": patente, "tipo": tipo, "vencimiento": vencimiento, "estado_registro": "ya_registrado"}, 200

    patente, tipo, vencimiento = extraer(contenido)
    archivo = os.path.basename(nombre)[:100]
    previo = datos.get(patente, {}).get(tipo)
    if previo and previo["vencimiento"] != vencimiento:
        cambio = {"patente": patente, "tipo": tipo, "vencimiento_actual": previo["vencimiento"],
                  "vencimiento_nuevo": vencimiento, "origen": f"lectura del PDF {archivo}",
                  "archivo": archivo, "sha256": sha}
        id_aprobacion = pausar_cambio(cambio)
        raise RequiereAprobacion(
            f"El PDF cambia la fecha registrada de {patente} {tipo}: necesita aprobacion humana.",
            datos={"aprobacion_id": id_aprobacion,
                   "propuesta": {k: cambio[k] for k in ("patente", "tipo", "vencimiento_actual", "vencimiento_nuevo")}})

    datos.setdefault(patente, {})[tipo] = {"vencimiento": vencimiento, "archivo": archivo, "sha256": sha}
    miniapp.guardar_datos(datos)
    return {"patente": patente, "tipo": tipo, "vencimiento": vencimiento, "estado_registro": "registrado"}, 201


# ---------------------------------------------------------------- supervision humana por HTTP
def _aplicar(propuesta):
    _datos()  # fija la ruta de datos configurada
    supervision.aplicar_en_flotapp(propuesta)


@lru_cache(maxsize=4)
def _grafo(ruta_checkpoints):
    return supervision.construir_grafo(_aplicar, supervision.abrir_checkpointer(ruta_checkpoints))


def _config(id_aprobacion):
    return {"configurable": {"thread_id": id_aprobacion}}


def pausar_cambio(cambio):
    """Ejecuta el grafo hasta interrupt(): el cambio queda pendiente en SQLite, sin aplicar."""
    id_aprobacion = uuid.uuid4().hex[:12]
    resultado = _grafo(config.ruta_supervision()).invoke({"cambio": cambio}, _config(id_aprobacion))
    if "__interrupt__" not in resultado:
        raise RuntimeError("El grafo de supervision no se detuvo para pedir aprobacion.")
    return id_aprobacion


def ver_aprobacion(id_aprobacion):
    estado = _grafo(config.ruta_supervision()).get_state(_config(id_aprobacion))
    if not estado.next:
        raise NoEncontrado("No hay una aprobacion pendiente con ese id (no existe o ya se decidio).")
    return {"id": id_aprobacion, "propuesta": estado.values["propuesta"]}


def decidir(id_aprobacion, aprobar):
    ver_aprobacion(id_aprobacion)
    resultado = _grafo(config.ruta_supervision()).invoke(Command(resume=aprobar), _config(id_aprobacion))
    return {"id": id_aprobacion, "aprobado": bool(resultado.get("aprobado")),
            "aplicado": bool(resultado.get("aplicado"))}
