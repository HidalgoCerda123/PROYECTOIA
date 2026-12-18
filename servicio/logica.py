"""Logica del servicio: une la API HTTP con el RAG, los datos de la flota y la supervision humana.

Todo error esperado es un ErrorServicio (servicio/fallas.py) con su estado HTTP y su codigo.

Flujo de un documento:  POST /documentos -> el modelo lo lee -> BORRADOR (202, nada registrado)
  -> la persona revisa y corrige -> POST /borradores/{id}/confirmar -> registrado (201)
     o, si cambia una fecha ya registrada, pausa con aprobacion del dueno (409 -> /aprobaciones/{id}).
"""
import base64
import glob
import hashlib
import json
import os
import re
import uuid
from collections import Counter
from datetime import date, datetime
from functools import lru_cache

from langgraph.types import Command

import consumir_gemini as gemini
import miniapp
import servicio_rag
import supervision
from servicio import almacen, auditoria, calendario_legal, config, ics
from servicio.fallas import (ArchivoInvalido, ArchivoMuyGrande, DatoInvalido, DocumentoIlegible,  # noqa: F401
                             ErrorServicio, ModeloNoDisponible, NoEncontrado, RequiereAprobacion)

TIPOS_VEHICULO = miniapp.TIPOS_VEHICULO
TIPO_LICENCIA = miniapp.TIPO_LICENCIA
FIRMAS = [(b"%PDF", "application/pdf", "pdf"), (b"\xff\xd8\xff", "image/jpeg", "jpg"),
          (b"\x89PNG\r\n\x1a\n", "image/png", "png")]
EXTENSIONES = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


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


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
FUENTE_FLOTA = "mi_flota.md"
PATRON_PROPIA = re.compile(r"\b(tengo|tenemos|mis?|nuestr[oa]s?|flota|me toca|nos toca)\b", re.IGNORECASE)
PATRON_PATENTE_TEXTO = re.compile(r"\b([A-Za-z]{4}\d{2}|[A-Za-z]{2}\d{4})\b")


def _fecha_larga(iso):
    d = date.fromisoformat(iso)
    return f"{iso} ({d.day} de {MESES[d.month - 1]} de {d.year})"


def es_pregunta_propia(pregunta, titulares=()):
    """La pregunta es sobre los datos del usuario (y no sobre la norma): posesivos, una patente o un titular."""
    if PATRON_PROPIA.search(pregunta) or PATRON_PATENTE_TEXTO.search(pregunta):
        return True
    texto = pregunta.casefold()
    return any(t.casefold().split()[0] in texto for t in titulares if t.strip())


def texto_flota(hoy=None):
    """Fragmento 'mi_flota.md' con lo registrado, agrupado por estado. Lo mas urgente va primero (el modelo
    simulado responde con las dos primeras frases)."""
    hoy = hoy or date.today()
    r = resumen(hoy)
    grupos = {"VENCIDO": [], "POR VENCER": [], "VIGENTE": [], "SIN VENCIMIENTO": []}
    for v in r["patentes"]:
        for d in v["documentos"]:
            if d["estado"] == "SIN VENCIMIENTO":
                grupos["SIN VENCIMIENTO"].append(f"{d['tipo']} de la patente {v['patente']}")
            else:
                verbo = "vencio el" if d["estado"] == "VENCIDO" else "vence el"
                grupos[d["estado"]].append(f"{d['tipo']} de la patente {v['patente']}, {verbo} {_fecha_larga(d['vencimiento'])}")
    for c in r["conductores"]:
        d = c["documentos"][0]
        if d["vencimiento"]:
            verbo = "vencio el" if d["estado"] == "VENCIDO" else "vence el"
            grupos[d["estado"]].append(f"Licencia de conducir de {c['titular']}, {verbo} {_fecha_larga(d['vencimiento'])}")
    lista = lambda xs: "; ".join(xs) if xs else "ninguno"  # noqa: E731
    lineas = [
        f"Documentos vencidos: {lista(grupos['VENCIDO'])}.",
        f"Documentos por vencer en 30 dias o menos: {lista(grupos['POR VENCER'])}.",
        f"Documentos vigentes: {lista(grupos['VIGENTE'])}.",
        f"Documentos sin vencimiento: {lista(grupos['SIN VENCIMIENTO'])}.",
    ]
    mant = [f"patente {v['patente']}: {v['mantencion']['estado']}, proxima mantencion a los "
            f"{v['mantencion']['proxima_km']} km (odometro en {v['mantencion']['km_actual']} km)"
            for v in r["patentes"] if v["mantencion"]]
    if mant:
        lineas.append(f"Mantenciones: {'; '.join(mant)}.")
    lineas.append(f"Estado calculado al {_fecha_larga(hoy.isoformat())}.")
    return "\n".join(lineas)


def consultar(pregunta):
    exigir_modelo()
    m = modo()
    extra = []
    titulares = [c["titular"] for c in _leer("conductores.json").values()]
    if es_pregunta_propia(pregunta, titulares):
        extra = [servicio_rag.Document(page_content=texto_flota(), metadata={"fuente": FUENTE_FLOTA})]
    r = _rag(m).consultar(pregunta, extra=extra, extra_primero=bool(extra))
    if r.metricas.get("error"):
        raise ModeloNoDisponible("No se pudo generar la respuesta en este momento. Intenta de nuevo en unos minutos.")
    return {"respuesta": r.respuesta, "fuentes": r.fuentes, "trace_id": r.trace_id, "modelo_activo": m}


# ---------------------------------------------------------------- almacenamiento
def _datos():
    miniapp.RUTA_DATOS = config.ruta_datos()
    return miniapp.cargar_datos()


def _guardar_datos(datos):
    miniapp.RUTA_DATOS = config.ruta_datos()
    miniapp.guardar_datos(datos)


def _leer(nombre):
    return almacen.leer_json(config.ruta(nombre), {})


def _escribir(nombre, datos):
    almacen.escribir_json(config.ruta(nombre), datos)


# ---------------------------------------------------------------- estados y resumen
def _estado(vencimiento, hoy):
    if vencimiento is None:
        return None, "SIN VENCIMIENTO"
    dias = (date.fromisoformat(vencimiento) - hoy).days
    return dias, miniapp.calcular_estado(dias)


def _documento(tipo, info, hoy):
    dias, estado = _estado(info.get("vencimiento"), hoy)
    return {"tipo": tipo, "vencimiento": info.get("vencimiento"), "estado": estado, "dias": dias,
            "tiene_archivo": _archivo_guardado(info.get("sha256")) is not None}


def estado_mantencion(m):
    proxima = m["ultima_km"] + m["cada_km"]
    restante = proxima - m["km_actual"]
    estado = "VENCIDO" if restante < 0 else "POR VENCER" if restante <= config.AVISO_KM else "VIGENTE"
    return {**m, "proxima_km": proxima, "restante_km": restante, "estado": estado}


def _orden_docs(docs):
    return sorted(docs, key=lambda d: (d["vencimiento"] is None, d["vencimiento"] or "", d["tipo"]))


def _vehiculo(patente, documentos, mantencion, hoy):
    return {"patente": patente,
            "documentos": _orden_docs([_documento(t, i, hoy) for t, i in documentos.items()]),
            "mantencion": estado_mantencion(mantencion) if mantencion else None}


def documentos_de(patente, hoy=None):
    hoy = hoy or date.today()
    datos, mantenciones = _datos(), _leer("mantenciones.json")
    if patente not in datos and patente not in mantenciones:
        raise NoEncontrado(f"No hay documentos registrados para la patente {patente}.")
    return _vehiculo(patente, datos.get(patente, {}), mantenciones.get(patente), hoy)


def conductores(hoy=None):
    hoy = hoy or date.today()
    salida = []
    for id_, c in sorted(_leer("conductores.json").items(), key=lambda x: x[1]["titular"]):
        doc = _documento(TIPO_LICENCIA, c, hoy)
        salida.append({"id": id_, "titular": c["titular"], "documentos": [doc]})
    return salida


def resumen(hoy=None):
    hoy = hoy or date.today()
    datos, mantenciones = _datos(), _leer("mantenciones.json")
    patentes = sorted(set(datos) | set(mantenciones))
    vehiculos = [_vehiculo(p, datos.get(p, {}), mantenciones.get(p), hoy) for p in patentes]
    personas = conductores(hoy)
    estados = [d["estado"] for v in vehiculos for d in v["documentos"]]
    estados += [d["estado"] for c in personas for d in c["documentos"]]
    estados += [v["mantencion"]["estado"] for v in vehiculos if v["mantencion"]]
    return {"patentes": vehiculos, "conductores": personas, "totales": dict(Counter(estados))}


# ---------------------------------------------------------------- archivos originales
def _detectar(nombre, contenido):
    extension = os.path.splitext(nombre or "")[1].lower().lstrip(".")
    for firma, mime, ext in FIRMAS:
        if contenido.startswith(firma) and EXTENSIONES.get(extension) == mime:
            return mime, ext
    raise ArchivoInvalido("El archivo debe ser un PDF o una foto JPG/PNG del documento.")


def _archivo_guardado(sha):
    if not sha:
        return None
    encontrados = glob.glob(os.path.join(config.ruta("archivos"), f"{sha}.*"))
    return encontrados[0] if encontrados else None


def _respuesta_archivo(info, nombre_base):
    ruta = _archivo_guardado(info.get("sha256"))
    if not ruta:
        raise NoEncontrado("El archivo original no esta guardado (se registro antes de que FLOTAPP guardara originales).")
    ext = ruta.rsplit(".", 1)[1]
    return ruta, EXTENSIONES[ext], f"{nombre_base}.{ext}"


def archivo_de(patente, tipo):
    info = _datos().get(patente, {}).get(tipo)
    if not info:
        raise NoEncontrado(f"La patente {patente} no tiene registrado el documento {tipo}.")
    return _respuesta_archivo(info, f"{patente}_{re.sub(r'[^A-Za-z0-9]+', '_', tipo)}")


def archivo_de_conductor(id_conductor):
    info = _leer("conductores.json").get(id_conductor)
    if not info:
        raise NoEncontrado("No existe ese conductor.")
    return _respuesta_archivo(info, f"licencia_{id_conductor}")


# ---------------------------------------------------------------- lectura con el modelo
# Modo simulado: los documentos de demostracion traen "PATENTE: X TIPO: Y VENCE: AAAA-MM-DD" (o VENCE: SIN),
# o "TITULAR: Nombre TIPO: Licencia de conducir VENCE: ...". En las fotos PNG va en un bloque de texto.
PATRON_SIMULADO = re.compile(r"(PATENTE|TITULAR):\s*(.+?)\s+TIPO:\s*(.+?)\s+VENCE:\s*(\d{4}-\d{2}-\d{2}|SIN)")


def extraer_simulado(contenido):
    m = PATRON_SIMULADO.search(contenido.decode("latin-1"))
    if not m:
        raise DocumentoIlegible("No se encontraron la patente, el tipo y el vencimiento en el documento.")
    clave, valor, tipo, vence = m.groups()
    return json.dumps({"patente": valor if clave == "PATENTE" else "", "tipo_documento": tipo,
                       "titular": valor if clave == "TITULAR" else None,
                       "fecha_vencimiento": None if vence == "SIN" else vence})


def extraer(contenido, mime="application/pdf"):
    """Devuelve {patente, tipo, vencimiento, titular} usando el mismo interpretar_lectura que la CLI."""
    if modo() == "simulado":
        texto = extraer_simulado(contenido)
    else:
        exigir_modelo()
        url, body = miniapp.armar_peticion_pdf(base64.b64encode(contenido).decode("ascii"), mime_type=mime)
        try:
            texto = miniapp.consultar_gemini(url, body)
        except gemini.ErrorTransitorio:
            raise ModeloNoDisponible("El servicio de IA no respondio. Intenta de nuevo en unos minutos.")
    try:
        lectura = miniapp.interpretar_lectura(texto)
    except RuntimeError as error:
        raise DocumentoIlegible(str(error))
    # Hallazgo de la corrida real (caso I-11): ante un PDF sin datos, el modelo, obligado por el esquema JSON,
    # invento la patente "NULL". Una patente sin formato chileno no se registra: se pide revisar el documento.
    if lectura["tipo"] != TIPO_LICENCIA and not miniapp.patente_valida(lectura["patente"]):
        raise DocumentoIlegible("La patente leida no tiene un formato chileno valido; revisa que el documento sea legible.")
    return lectura


def _buscar_registrado(sha):
    existente = miniapp.buscar_por_hash(_datos(), sha)
    if existente:
        patente, tipo, vencimiento = existente
        return {"patente": patente, "titular": None, "tipo": tipo, "vencimiento": vencimiento}
    for c in _leer("conductores.json").values():
        if c.get("sha256") == sha:
            return {"patente": None, "titular": c["titular"], "tipo": TIPO_LICENCIA, "vencimiento": c["vencimiento"]}
    return None


def _salida(lectura, estado_registro, borrador_id=None):
    return {"estado_registro": estado_registro, "borrador_id": borrador_id, "patente": lectura["patente"],
            "titular": lectura["titular"], "tipo": lectura["tipo"], "vencimiento": lectura["vencimiento"],
            "advertencias": calendario_legal.advertencias(lectura["tipo"], lectura["patente"], lectura["vencimiento"])}


def subir_documento(nombre, contenido, usuario="sistema"):
    """Lee un PDF o foto y deja un BORRADOR para revisar. Devuelve (cuerpo, estado_http)."""
    if len(contenido) > config.MAX_PDF_BYTES:
        raise ArchivoMuyGrande(f"El archivo supera el maximo de {config.MAX_PDF_BYTES // (1024 * 1024)} MB.")
    mime, ext = _detectar(nombre, contenido)
    sha = hashlib.sha256(contenido).hexdigest()

    registrado = _buscar_registrado(sha)
    if registrado:  # el mismo archivo no vuelve a pagar una lectura del modelo
        return _salida(registrado, "ya_registrado"), 200
    for b in _leer("borradores.json").values():
        if b["sha256"] == sha:
            return _salida(b["lectura"], "pendiente_confirmacion", b["id"]), 202

    lectura = extraer(contenido, mime)
    id_borrador = uuid.uuid4().hex[:12]
    almacen.escribir_bytes(os.path.join(config.ruta("archivos"), "pendientes", f"{id_borrador}.{ext}"), contenido)
    with almacen.CERROJO:
        borradores = _leer("borradores.json")
        borradores[id_borrador] = {"id": id_borrador, "lectura": lectura, "archivo": os.path.basename(nombre)[:100],
                                   "sha256": sha, "ext": ext, "modo": modo(), "usuario": usuario,
                                   "creado": datetime.now().isoformat(timespec="seconds")}
        _escribir("borradores.json", borradores)
    auditoria.registrar(usuario, "documento_leido", borrador=id_borrador, tipo=lectura["tipo"],
                        patente=lectura["patente"])
    return _salida(lectura, "pendiente_confirmacion", id_borrador), 202


def subir_lote(archivos, usuario="sistema"):
    """Subida en masa: cada archivo pasa por el mismo subir_documento (lee, detecta la patente o el titular y
    deja un borrador). Un archivo que falla no detiene a los demas; si el modelo no esta disponible, los que
    faltan se informan sin intentarlo. archivos = [(nombre, contenido)]."""
    if not archivos:
        raise DatoInvalido("Envia al menos un archivo.")
    if len(archivos) > config.MAX_LOTE:
        raise DatoInvalido(f"Se pueden subir hasta {config.MAX_LOTE} archivos por vez.")
    resultados, caido = [], None
    for nombre, contenido in archivos:
        nombre = os.path.basename(nombre or "archivo")[:100]
        if caido:
            resultados.append({"archivo": nombre, "error": caido})
            continue
        try:
            cuerpo, _ = subir_documento(nombre, contenido, usuario)
            resultados.append({"archivo": nombre, "lectura": cuerpo})
        except ErrorServicio as error:
            falla = {"codigo": error.codigo, "mensaje": error.mensaje}
            if isinstance(error, ModeloNoDisponible):
                caido = falla
            resultados.append({"archivo": nombre, "error": falla})
    leidos = [r["lectura"] for r in resultados if "lectura" in r]
    grupos = {}
    for lectura in leidos:
        clave = lectura["patente"] or f"Conductor: {lectura['titular']}"
        grupos.setdefault(clave, []).append(lectura["tipo"])
    auditoria.registrar(usuario, "lote_subido", archivos=len(archivos), leidos=len(leidos),
                        con_error=len(archivos) - len(leidos))
    return {"total": len(archivos), "leidos": len(leidos), "con_error": len(archivos) - len(leidos),
            "por_vehiculo": [{"clave": k, "tipos": v} for k, v in sorted(grupos.items())],
            "resultados": resultados}


def listar_borradores():
    return [_salida(b["lectura"], "pendiente_confirmacion", b["id"]) | {"archivo": b["archivo"], "creado": b["creado"]}
            for b in sorted(_leer("borradores.json").values(), key=lambda b: b["creado"])]


def _borrador(id_borrador):
    b = _leer("borradores.json").get(id_borrador)
    if not b:
        raise NoEncontrado("No hay un borrador pendiente con ese id (no existe, ya se confirmo o se descarto).")
    return b


def ver_borrador(id_borrador):
    b = _borrador(id_borrador)
    return _salida(b["lectura"], "pendiente_confirmacion", b["id"]) | {"archivo": b["archivo"], "creado": b["creado"]}


def _quitar_borrador(b, destino=None):
    pendiente = os.path.join(config.ruta("archivos"), "pendientes", f"{b['id']}.{b['ext']}")
    if os.path.exists(pendiente):
        if destino:
            os.replace(pendiente, destino)
        else:
            os.remove(pendiente)
    borradores = _leer("borradores.json")
    borradores.pop(b["id"], None)
    _escribir("borradores.json", borradores)


def _final(lectura, correcciones):
    """Aplica las correcciones de la persona y valida el resultado."""
    final = dict(lectura)
    for campo in ("patente", "titular", "tipo", "vencimiento"):
        if correcciones.get(campo) is not None:
            final[campo] = correcciones[campo]
    if correcciones.get("sin_vencimiento"):
        final["vencimiento"] = None
    if final["tipo"] not in miniapp.TIPOS_DOCUMENTO:
        raise DatoInvalido(f"tipo: debe ser uno de {', '.join(miniapp.TIPOS_DOCUMENTO)}.")
    if final["tipo"] == TIPO_LICENCIA:
        final["patente"] = None
        final["titular"] = " ".join((final.get("titular") or "").split())[:80]
        if len(final["titular"]) < 3:
            raise DatoInvalido("titular: una licencia necesita el nombre del titular.")
    else:
        final["titular"] = None
        final["patente"] = (final.get("patente") or "").upper().strip()
        if not miniapp.patente_valida(final["patente"]):
            raise DatoInvalido("patente: formato chileno AAAA11, AA1111 o AAA11.")
    return final


def _anotar_lectura(b, resultado, corregidos=()):
    almacen.anexar_jsonl(config.ruta("lecturas.jsonl"), {
        "fecha": datetime.now().isoformat(timespec="seconds"), "modo": b.get("modo"), "tipo": b["lectura"]["tipo"],
        "resultado": resultado, "corregidos": list(corregidos)})


def confirmar_borrador(id_borrador, correcciones, usuario="sistema"):
    """Registra lo que la persona reviso. Devuelve (cuerpo, estado_http); un cambio de fecha -> 409."""
    with almacen.CERROJO:
        b = _borrador(id_borrador)
        final = _final(b["lectura"], correcciones)
        corregidos = [c for c in ("patente", "titular", "tipo", "vencimiento") if final[c] != b["lectura"][c]]
        destino = os.path.join(config.ruta("archivos"), f"{b['sha256']}.{b['ext']}")
        registro = {"vencimiento": final["vencimiento"], "archivo": b["archivo"], "sha256": b["sha256"]}

        if final["tipo"] == TIPO_LICENCIA:
            personas = _leer("conductores.json")
            id_c = next((k for k, c in personas.items() if c["titular"].casefold() == final["titular"].casefold()),
                        uuid.uuid4().hex[:8])
            previo = personas.get(id_c, {}).get("vencimiento")
            personas[id_c] = {"titular": final["titular"], **registro}
            _escribir("conductores.json", personas)
            _quitar_borrador(b, destino)
            _anotar_lectura(b, "confirmado", corregidos)
            auditoria.registrar(usuario, "licencia_registrada", titular=final["titular"], de=previo,
                                a=final["vencimiento"], corregidos=corregidos or None)
            return _salida(final, "registrado"), 201

        datos = _datos()
        previo = datos.get(final["patente"], {}).get(final["tipo"])
        _quitar_borrador(b, destino)
        _anotar_lectura(b, "confirmado", corregidos)
        if previo and previo.get("vencimiento") != final["vencimiento"]:
            cambio = {"patente": final["patente"], "tipo": final["tipo"], "vencimiento_actual": previo.get("vencimiento"),
                      "vencimiento_nuevo": final["vencimiento"], "origen": f"documento {b['archivo']} revisado por {usuario}",
                      "archivo": b["archivo"], "sha256": b["sha256"]}
            id_aprobacion = pausar_cambio(cambio)
            auditoria.registrar(usuario, "cambio_pausado", aprobacion=id_aprobacion, patente=final["patente"],
                                tipo=final["tipo"], de=previo.get("vencimiento"), a=final["vencimiento"])
            raise RequiereAprobacion(
                f"El documento cambia la fecha registrada de {final['patente']} {final['tipo']}: necesita aprobacion del dueno.",
                datos={"aprobacion_id": id_aprobacion,
                       "propuesta": {k: cambio[k] for k in ("patente", "tipo", "vencimiento_actual", "vencimiento_nuevo")}})
        datos.setdefault(final["patente"], {})[final["tipo"]] = registro
        _guardar_datos(datos)
        auditoria.registrar(usuario, "documento_registrado", patente=final["patente"], tipo=final["tipo"],
                            a=final["vencimiento"], corregidos=corregidos or None)
        return _salida(final, "registrado"), 201


def descartar_borrador(id_borrador, usuario="sistema"):
    with almacen.CERROJO:
        b = _borrador(id_borrador)
        _quitar_borrador(b)
        _anotar_lectura(b, "descartado")
    auditoria.registrar(usuario, "borrador_descartado", borrador=id_borrador, tipo=b["lectura"]["tipo"])
    return {"id": id_borrador, "descartado": True}


def metricas_lectura():
    filas = almacen.leer_jsonl(config.ruta("lecturas.jsonl"))
    confirmadas = [f for f in filas if f["resultado"] == "confirmado"]
    corregidas = [f for f in confirmadas if f["corregidos"]]
    por_campo = Counter(c for f in corregidas for c in f["corregidos"])
    return {"leidos": len(filas), "confirmados": len(confirmadas), "sin_correccion": len(confirmadas) - len(corregidas),
            "con_correccion": len(corregidas), "descartados": len(filas) - len(confirmadas),
            "tasa_acierto": round((len(confirmadas) - len(corregidas)) / len(confirmadas), 3) if confirmadas else None,
            "correcciones_por_campo": dict(por_campo)}


# ---------------------------------------------------------------- mantenciones y calendario
def registrar_mantencion(patente, km_actual, ultima_km, cada_km, usuario="sistema"):
    if ultima_km > km_actual:
        raise DatoInvalido("ultima_km: la ultima mantencion no puede tener mas kilometros que el odometro actual.")
    with almacen.CERROJO:
        mantenciones = _leer("mantenciones.json")
        mantenciones[patente] = {"km_actual": km_actual, "ultima_km": ultima_km, "cada_km": cada_km,
                                 "actualizado": date.today().isoformat()}
        _escribir("mantenciones.json", mantenciones)
    auditoria.registrar(usuario, "mantencion_actualizada", patente=patente, km_actual=km_actual,
                        proxima_km=ultima_km + cada_km)
    return {"patente": patente, **estado_mantencion(mantenciones[patente])}


def calendario(patente=None):
    eventos = []
    for p, docs in _datos().items():
        if patente and p != patente:
            continue
        for tipo, info in docs.items():
            if info.get("vencimiento"):
                eventos.append({"clave": f"{p}|{tipo}", "fecha": info["vencimiento"], "titulo": f"Vence {tipo} · {p}",
                                "descripcion": f"FLOTAPP: el {tipo} de la patente {p} vence este dia."})
    if not patente:
        for id_, c in _leer("conductores.json").items():
            if c.get("vencimiento"):
                eventos.append({"clave": f"licencia|{id_}", "fecha": c["vencimiento"],
                                "titulo": f"Vence licencia de conducir · {c['titular']}",
                                "descripcion": f"FLOTAPP: la licencia de {c['titular']} vence este dia."})
    if patente and not eventos and patente not in _datos():
        raise NoEncontrado(f"No hay documentos registrados para la patente {patente}.")
    return ics.generar(eventos)


def sugerencias(patente):
    sugerido = calendario_legal.sugerencias(patente)
    registrados = _datos().get(patente, {})
    for s in sugerido["sugerencias"]:
        s["registrado"] = registrados.get(s["tipo"], {}).get("vencimiento")
    return sugerido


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
    with almacen.CERROJO:
        pendientes = _leer("aprobaciones.json")
        pendientes[id_aprobacion] = datetime.now().isoformat(timespec="seconds")
        _escribir("aprobaciones.json", pendientes)
    return id_aprobacion


def listar_aprobaciones():
    """Cambios en pausa esperando al dueno (el indice vive en aprobaciones.json; el estado, en SQLite)."""
    salida, vigentes = [], {}
    for id_aprobacion, creado in sorted(_leer("aprobaciones.json").items(), key=lambda x: x[1]):
        try:
            salida.append(ver_aprobacion(id_aprobacion) | {"creado": creado})
            vigentes[id_aprobacion] = creado
        except NoEncontrado:
            pass
    return salida


def ver_aprobacion(id_aprobacion):
    estado = _grafo(config.ruta_supervision()).get_state(_config(id_aprobacion))
    if not estado.next:
        raise NoEncontrado("No hay una aprobacion pendiente con ese id (no existe o ya se decidio).")
    propuesta = {k: v for k, v in estado.values["propuesta"].items() if k != "sha256"}
    return {"id": id_aprobacion, "propuesta": propuesta}


def decidir(id_aprobacion, aprobar, usuario="sistema"):
    propuesta = ver_aprobacion(id_aprobacion)["propuesta"]
    with almacen.CERROJO:
        resultado = _grafo(config.ruta_supervision()).invoke(Command(resume=aprobar), _config(id_aprobacion))
        pendientes = _leer("aprobaciones.json")
        pendientes.pop(id_aprobacion, None)
        _escribir("aprobaciones.json", pendientes)
    salida = {"id": id_aprobacion, "aprobado": bool(resultado.get("aprobado")), "aplicado": bool(resultado.get("aplicado"))}
    auditoria.registrar(usuario, "cambio_aprobado" if salida["aplicado"] else "cambio_rechazado", aprobacion=id_aprobacion,
                        patente=propuesta["patente"], tipo=propuesta["tipo"], de=propuesta.get("vencimiento_actual"),
                        a=propuesta.get("vencimiento_nuevo"))
    return salida
