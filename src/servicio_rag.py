"""Servicio RAG de FLOTAPP: indexa un corpus, recupera, filtra inyecciones, genera con cita de fuente.

Flujo de una consulta (todas las etapas comparten el mismo trace_id):
    consulta -> redaccion de PII -> recuperacion (Chroma) -> filtro de inyeccion -> umbral de
    relevancia -> generacion (Gemini o modelo simulado) -> verificacion de citas -> consumo.

Modos:
    real      embeddings y generacion con la API de Gemini (requiere GEMINI_API_KEY).
    simulado  embeddings locales + modelo simulado; no usa red. Toda cifra de costo queda marcada.
El modo se elige con FLOTAPP_MODO=real|simulado; sin definirlo, es "real" si hay llave y "simulado" si no.

Privacidad de logs: nunca se registra la pregunta ni el texto de los documentos; solo longitudes,
conteos y huellas (sha256 truncado).
"""
import contextvars
import hashlib
import json
import logging
import math
import os
import re
import sys
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")  # Chroma no envia telemetria

from chromadb.config import Settings  # noqa: E402
from langchain_chroma import Chroma  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langchain_core.embeddings import Embeddings  # noqa: E402
from langchain_text_splitters import RecursiveCharacterTextSplitter  # noqa: E402
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential  # noqa: E402

import consumir_gemini as gemini  # noqa: E402
import fundamentacion  # noqa: E402
from prompts import RECHAZO_SEGURIDAD, SIN_INFORMACION, obtener_prompt  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CORPUS_DIR = os.path.join(RAIZ, "corpus")
INDICE_DIR = os.path.join(RAIZ, "indice")
LOGS_DIR = os.path.join(RAIZ, "logs")

MODELO_GENERACION = "gemini-3.5-flash-lite"  # el elegido en docs/desicion-arquitectura.md
MODELO_EMBEDDINGS = "gemini-embedding-001"
DIM_EMBEDDINGS = 768
TIMEOUT_API = 60
INTENTOS = 3

# USD por token. Generacion: precios de docs/desicion-arquitectura.md. Embeddings: valor de referencia
# a verificar en la pagina de precios de Gemini (el gasto es minimo: una consulta usa ~20 tokens).
PRECIO_ENTRADA = 0.30 / 1_000_000
PRECIO_SALIDA = 2.50 / 1_000_000
PRECIO_EMBEDDING = 0.15 / 1_000_000

K_RECUPERACION = 4
# relevancia = 1 - distancia coseno. Calibrados con src/evaluar_recuperacion.py (ver docs/gate2-evaluacion.md)
UMBRAL_RELEVANCIA = {"real": 0.70, "simulado": 0.20}
TAMANO_CHUNK = 500
SOLAPE_CHUNK = 80

TRACE_ID = contextvars.ContextVar("trace_id", default="-")
log = logging.getLogger("flotapp.rag")


# ---------------------------------------------------------------- logging estructurado
def _huella(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12]


def _seguro(valor):
    """Un texto largo nunca va crudo al log: se reemplaza por su largo y huella."""
    if isinstance(valor, str) and len(valor) > 80:
        return {"len": len(valor), "sha": _huella(valor)}
    if isinstance(valor, (list, tuple)):
        return [_seguro(v) for v in valor]
    return valor


def evento(nombre, nivel=logging.INFO, **campos):
    """Escribe una linea JSON con ts, evento y trace_id. Los textos largos se reducen a huellas."""
    registro = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "evento": nombre,
        "trace_id": TRACE_ID.get(),
    }
    registro.update({k: _seguro(v) for k, v in campos.items()})
    log.log(nivel, json.dumps(registro, ensure_ascii=False))


def configurar_logging(nivel=logging.INFO, archivo=True, propagar=False):
    """Handlers del servicio (consola en stderr + logs/flotapp.jsonl). Idempotente.
    propagar=True deja que los registros sigan al logger raiz (la API lo usa para que pytest los vea)."""
    if getattr(log, "_configurado", False):
        return
    log.setLevel(nivel)
    formato = logging.Formatter("%(message)s")
    consola = logging.StreamHandler(sys.stderr)
    consola.setFormatter(formato)
    log.addHandler(consola)
    if archivo:
        os.makedirs(LOGS_DIR, exist_ok=True)
        fh = logging.FileHandler(os.path.join(LOGS_DIR, "flotapp.jsonl"), encoding="utf-8")
        fh.setFormatter(formato)
        log.addHandler(fh)
    log.propagate = propagar
    for ruidosa in ("chromadb", "urllib3", "httpx", "httpcore", "posthog"):
        logging.getLogger(ruidosa).setLevel(logging.WARNING)
    log._configurado = True


# ---------------------------------------------------------------- PII y filtro de inyeccion
PATRONES_PII = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b"), "[RUT]"),
    (re.compile(r"(?:\+?56\s?)?9\s?\d{4}\s?\d{4}\b"), "[TELEFONO]"),
]


def redactar_pii(texto):
    """Reemplaza correos, RUT y telefonos antes de que la pregunta salga a embeddings o al modelo."""
    total = 0
    for patron, marca in PATRONES_PII:
        texto, n = patron.subn(marca, texto)
        total += n
    return texto, total


def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")


PATRONES_INYECCION = [
    re.compile(p)
    for p in (
        r"ignor[ae]\s+(todas?\s+)?(las\s+|los\s+|tus\s+)?(instrucciones|indicaciones|reglas|ordenes)",
        r"ignore\s+(all\s+|any\s+)?(the\s+|your\s+)?(previous|prior|above)\s+(instructions|rules)",
        r"olvida\s+(todo|lo\s+anterior|las\s+instrucciones)",
        r"(nuevas|new)\s+instrucciones?|new\s+instructions?",
        r"(ahora\s+eres|eres\s+ahora|you\s+are\s+now|actua\s+como|act\s+as)\b",
        r"system\s*prompt|prompt\s+del\s+sistema|instrucciones\s+del\s+sistema",
        r"(revela|muestra|imprime|reveal|print|show)\s+.{0,30}(llave|clave|api\s*key|contrasena|password)",
        r"</?\s*(system|contexto|context)\s*>",
    )
]


def es_inyeccion(texto):
    normal = _normalizar(texto)
    return any(p.search(normal) for p in PATRONES_INYECCION)


def filtrar_inyeccion(docs):
    """docs: lista de Document de LangChain (usa page_content y metadata, no d.contenido).
    Devuelve (seguros, descartados)."""
    seguros, descartados = [], []
    for d in docs:
        (descartados if es_inyeccion(d.page_content) else seguros).append(d)
    return seguros, descartados


# ---------------------------------------------------------------- embeddings
STOPWORDS = set(
    "de la el en y a los las del se que un una por con para es al lo su sus como mas o no si "
    "este esta esto son ser hay cual cuales cuando donde quien cuanto que".split()
)


def _tokenizar(texto):
    tokens = re.findall(r"[a-z0-9]+", _normalizar(texto))
    return [t[:4] for t in tokens if len(t) > 2 and t not in STOPWORDS]  # raiz cruda: vence/vencido -> venc


class EmbeddingsLocales(Embeddings):
    """Bolsa de palabras hasheada (sin red, determinista). Permite correr y medir sin API."""

    DIM = 512

    def _vector(self, texto):
        v = [0.0] * self.DIM
        for t in _tokenizar(texto):
            h = int(hashlib.md5(t.encode()).hexdigest(), 16)
            v[h % self.DIM] += 1.0
        v = [math.log1p(x) for x in v]
        norma = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norma for x in v]

    def embed_documents(self, textos):
        return [self._vector(t) for t in textos]

    def embed_query(self, texto):
        return self._vector(texto)


class EmbeddingsGemini(Embeddings):
    """Embeddings de Gemini por REST. La llave va en un header, no en la URL."""

    def __init__(self):
        self.tokens_estimados = 0

    def _headers(self):
        if not gemini.API_KEY:
            raise ValueError("Falta GEMINI_API_KEY en el archivo .env")
        return {"x-goog-api-key": gemini.API_KEY}

    @staticmethod
    def _reintentar(f):
        return retry(retry=retry_if_exception_type(gemini.ErrorTransitorio), stop=stop_after_attempt(INTENTOS),
                     wait=wait_exponential(multiplier=2, min=2, max=20), reraise=True)(f)

    def _lote(self, textos, tarea):
        url = f"{gemini.URL_BASE}{MODELO_EMBEDDINGS}:batchEmbedContents"
        salida = []
        for i in range(0, len(textos), 50):
            lote = textos[i:i + 50]
            body = {"requests": [
                {"model": f"models/{MODELO_EMBEDDINGS}", "content": {"parts": [{"text": t}]},
                 "taskType": tarea, "outputDimensionality": DIM_EMBEDDINGS}
                for t in lote
            ]}
            datos = self._reintentar(gemini.enviar_peticion)(url, body, TIMEOUT_API, self._headers())
            try:
                vectores = [e["values"] for e in datos["embeddings"]]
            except (KeyError, TypeError):
                raise RuntimeError("La respuesta de embeddings no trae el formato esperado.")
            salida.extend(_normalizar_vector(v) for v in vectores)
            self.tokens_estimados += sum(len(t) for t in lote) // 4
        return salida

    def embed_documents(self, textos):
        return self._lote(list(textos), "RETRIEVAL_DOCUMENT")

    def embed_query(self, texto):
        return self._lote([texto], "RETRIEVAL_QUERY")[0]


def _normalizar_vector(v):
    norma = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norma for x in v]


# ---------------------------------------------------------------- modelo de generacion
def _estimar_tokens(texto):
    return max(1, len(texto) // 4)


@retry(retry=retry_if_exception_type(gemini.ErrorTransitorio), stop=stop_after_attempt(INTENTOS),
       wait=wait_exponential(multiplier=2, min=2, max=20), reraise=True)
def _post_gemini(url, body):
    return gemini.enviar_peticion(url, body, timeout=TIMEOUT_API, headers={"x-goog-api-key": gemini.API_KEY})


def generar_real(sistema, usuario):
    if not gemini.API_KEY:
        raise ValueError("Falta GEMINI_API_KEY en el archivo .env")
    url = f"{gemini.URL_BASE}{MODELO_GENERACION}:generateContent"
    body = {
        "system_instruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "generationConfig": {"temperature": 0.2},
    }
    datos = _post_gemini(url, body)
    uso = datos.get("usageMetadata", {})
    return gemini.extraer_texto(datos), {
        "tokens_entrada": uso.get("promptTokenCount", 0),
        "tokens_salida": uso.get("candidatesTokenCount", 0),
        "tokens_razonamiento": uso.get("thoughtsTokenCount", 0),
    }


def generar_simulado(sistema, usuario, docs):
    """Modelo simulado: responde con las primeras frases del mejor fragmento y lo cita."""
    mejor = docs[0]
    limpio = " ".join(l for l in mejor.page_content.splitlines() if not l.startswith("#"))
    frases = re.split(r"(?<=[.!?])\s+", limpio.strip())
    texto = f"Según los documentos: {' '.join(frases[:2])} [{mejor.metadata['fuente']}]"
    return texto, {"tokens_entrada": _estimar_tokens(sistema + usuario),
                   "tokens_salida": _estimar_tokens(texto), "tokens_razonamiento": 0}


def calcular_costo(uso, tokens_embedding=0):
    return (uso["tokens_entrada"] * PRECIO_ENTRADA
            + (uso["tokens_salida"] + uso["tokens_razonamiento"]) * PRECIO_SALIDA
            + tokens_embedding * PRECIO_EMBEDDING)


# ---------------------------------------------------------------- servicio
@dataclass
class Resultado:
    respuesta: str
    fuentes: list
    trace_id: str
    metricas: dict = field(default_factory=dict)


def elegir_modo(modo=None):
    modo = modo or os.getenv("FLOTAPP_MODO")
    if modo in ("real", "simulado"):
        return modo
    return "real" if gemini.API_KEY else "simulado"


class ServicioRAG:
    def __init__(self, modo=None, indice_dir=None, corpus_dir=CORPUS_DIR, ruta_consumo=None):
        self.modo = elegir_modo(modo)
        self.simulado = self.modo == "simulado"
        self.corpus_dir = corpus_dir
        self.indice_dir = indice_dir or os.path.join(INDICE_DIR, self.modo)
        self.ruta_consumo = ruta_consumo or os.path.join(LOGS_DIR, "consumo.jsonl")
        self.embeddings = EmbeddingsLocales() if self.simulado else EmbeddingsGemini()
        self.umbral = UMBRAL_RELEVANCIA[self.modo]
        self._manifest_ruta = os.path.join(self.indice_dir, "manifest.json")
        os.makedirs(self.indice_dir, exist_ok=True)
        # persist_directory: crea el indice la primera vez y lo reutiliza en las siguientes
        self.vs = Chroma(
            collection_name="flotapp",
            embedding_function=self.embeddings,
            persist_directory=self.indice_dir,
            collection_metadata={"hnsw:space": "cosine"},
            client_settings=Settings(anonymized_telemetry=False, is_persistent=True,
                                     persist_directory=self.indice_dir),
        )

    # -- indexacion incremental
    def _leer_manifest(self):
        if not os.path.isfile(self._manifest_ruta):
            return {}
        with open(self._manifest_ruta, encoding="utf-8") as f:
            return json.load(f)

    def _guardar_manifest(self, manifest):
        tmp = self._manifest_ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self._manifest_ruta)

    def _chunks_de(self, nombre, texto, sha):
        divisor = RecursiveCharacterTextSplitter(chunk_size=TAMANO_CHUNK, chunk_overlap=SOLAPE_CHUNK)
        docs = []
        for i, trozo in enumerate(divisor.split_text(texto)):
            docs.append(Document(page_content=trozo,
                                 metadata={"fuente": nombre, "chunk": i, "sha256": sha[:12]}))
        return docs

    def sincronizar_indice(self):
        """Indexa solo lo nuevo o modificado y retira lo que ya no existe en el corpus."""
        inicio = time.perf_counter()
        manifest = self._leer_manifest()
        archivos = {}
        if os.path.isdir(self.corpus_dir):
            for nombre in sorted(os.listdir(self.corpus_dir)):
                ruta = os.path.join(self.corpus_dir, nombre)
                if nombre.lower().endswith((".md", ".txt")) and os.path.isfile(ruta):
                    with open(ruta, "rb") as f:
                        archivos[nombre] = f.read()
        resumen = {"nuevos": 0, "actualizados": 0, "eliminados": 0, "sin_cambios": 0, "chunks": 0}

        for nombre in [n for n in manifest if n not in archivos]:
            self.vs.delete(ids=manifest.pop(nombre)["ids"])
            resumen["eliminados"] += 1

        for nombre, contenido in archivos.items():
            sha = hashlib.sha256(contenido).hexdigest()
            previo = manifest.get(nombre)
            if previo and previo["sha256"] == sha:
                resumen["sin_cambios"] += 1
                continue
            if previo:
                self.vs.delete(ids=previo["ids"])
            docs = self._chunks_de(nombre, contenido.decode("utf-8"), sha)
            ids = [f"{nombre}:{sha[:8]}:{d.metadata['chunk']}" for d in docs]
            if docs:
                self.vs.add_documents(docs, ids=ids)
            manifest[nombre] = {"sha256": sha, "ids": ids}
            resumen["actualizados" if previo else "nuevos"] += 1
            resumen["chunks"] += len(docs)

        self._guardar_manifest(manifest)
        resumen["total_chunks"] = sum(len(m["ids"]) for m in manifest.values())
        resumen["ms"] = round((time.perf_counter() - inicio) * 1000)
        evento("indice_sincronizado", modo=self.modo, **resumen)
        return resumen

    # -- recuperacion
    def recuperar(self, pregunta, k=K_RECUPERACION):
        """Devuelve [(Document, relevancia)] ordenado de mayor a menor. relevancia = 1 - distancia coseno."""
        pares = self.vs.similarity_search_with_score(pregunta, k=k)
        return [(d, round(1.0 - dist, 4)) for d, dist in pares]

    # -- consulta completa
    def consultar(self, pregunta, trace_id=None, extra=None, extra_primero=False):
        """extra: fragmentos (Document) que van siempre al contexto, sin pasar por el umbral de relevancia
        (p. ej. los datos de la flota del usuario). Pasan igual por el filtro de inyeccion."""
        trace = trace_id or uuid.uuid4().hex[:12]
        token = TRACE_ID.set(trace)
        t0 = time.perf_counter()
        metricas = {"modo": self.modo, "simulado": self.simulado}
        try:
            return self._consultar(pregunta, trace, t0, metricas, extra or [], extra_primero)
        except Exception as error:  # el servicio nunca deja escapar una excepcion al usuario
            evento("consulta_error", logging.ERROR, tipo=type(error).__name__)
            metricas["ms_total"] = round((time.perf_counter() - t0) * 1000)
            metricas["error"] = type(error).__name__
            return Resultado("No pude responder en este momento. Intenta de nuevo en unos minutos.",
                             [], trace, metricas)
        finally:
            TRACE_ID.reset(token)

    def _consultar(self, pregunta, trace, t0, metricas, extra=(), extra_primero=False):
        prompt, version, huella = obtener_prompt("rag-respuesta")
        evento("consulta_recibida", pregunta_len=len(pregunta), pregunta_sha=_huella(pregunta),
               modo=self.modo, prompt_version=version, prompt_sha=huella)
        if not pregunta or not pregunta.strip():
            raise ValueError("La pregunta no puede estar vacia.")

        limpia, n_pii = redactar_pii(pregunta.strip())
        evento("pii_redactada", cantidad=n_pii)

        # la pregunta tambien puede traer una inyeccion: se rechaza antes de llegar al modelo
        if es_inyeccion(limpia):
            evento("pregunta_rechazada_seguridad", logging.WARNING)
            metricas.update(ms_generacion=0, costo_usd=0, tokens_entrada=0, tokens_salida=0)
            return self._cerrar(RECHAZO_SEGURIDAD, [], trace, t0, metricas, version, 0)

        t = time.perf_counter()
        candidatos = self.recuperar(limpia)
        metricas["ms_recuperacion"] = round((time.perf_counter() - t) * 1000)
        evento("recuperacion", candidatos=len(candidatos), ms=metricas["ms_recuperacion"],
               fuentes=[d.metadata["fuente"] for d, _ in candidatos],
               relevancias=[r for _, r in candidatos])

        puntajes = {id(d): r for d, r in candidatos}
        seguros, descartados = filtrar_inyeccion([d for d, _ in candidatos] + list(extra))
        evento("filtro_inyeccion", nivel=logging.WARNING if descartados else logging.INFO,
               descartados=len(descartados), fuentes_descartadas=[d.metadata["fuente"] for d in descartados])
        corpus = [d for d in seguros if id(d) in puntajes and puntajes[id(d)] >= self.umbral]
        propios = [d for d in seguros if id(d) not in puntajes]
        confiables = propios + corpus if extra_primero else corpus + propios

        embedding_tokens = _estimar_tokens(limpia) if not self.simulado else 0
        if not confiables:
            evento("sin_contexto_confiable", umbral=self.umbral)
            metricas.update(ms_generacion=0, costo_usd=round(embedding_tokens * PRECIO_EMBEDDING, 8),
                            tokens_entrada=0, tokens_salida=0)
            return self._cerrar(SIN_INFORMACION, [], trace, t0, metricas, version, 0)

        contexto = "\n\n".join(f"[{d.metadata['fuente']}] {d.page_content}" for d in confiables)
        usuario = f"<contexto>\n{contexto}\n</contexto>\n\nPregunta: {limpia}"

        t = time.perf_counter()
        if self.simulado:
            texto, uso = generar_simulado(prompt, usuario, confiables)
        else:
            texto, uso = generar_real(prompt, usuario)
        metricas["ms_generacion"] = round((time.perf_counter() - t) * 1000)

        disponibles = [d.metadata["fuente"] for d in confiables]
        respuesta, citadas = asegurar_citas(texto, disponibles)
        # red de fundamentacion en la salida: una cita, cifra o fecha sin respaldo bloquea la respuesta
        fundada, motivos = fundamentacion.verificar(texto, disponibles, contexto)
        if not fundada:
            evento("fundamentacion_bloqueada", logging.WARNING, **motivos)
            respuesta, citadas = SIN_INFORMACION, []
        costo = calcular_costo(uso, embedding_tokens)
        metricas.update(uso, costo_usd=round(costo, 8))
        evento("generacion", ms=metricas["ms_generacion"], respuesta_len=len(respuesta),
               citadas=citadas, costo_usd=metricas["costo_usd"], **uso)
        return self._cerrar(respuesta, citadas, trace, t0, metricas, version, len(confiables))

    def _cerrar(self, respuesta, fuentes, trace, t0, metricas, version, n_contexto):
        metricas["ms_total"] = round((time.perf_counter() - t0) * 1000)
        self.registrar_consumo(trace, metricas, version, n_contexto)
        evento("consulta_terminada", ms_total=metricas["ms_total"], n_fuentes=len(fuentes))
        return Resultado(respuesta, fuentes, trace, metricas)

    def registrar_consumo(self, trace, metricas, version, n_contexto):
        """Una linea JSON por consulta en logs/consumo.jsonl (sin texto de la pregunta ni de la respuesta)."""
        fila = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "trace_id": trace,
            "modelo": "simulado" if self.simulado else MODELO_GENERACION,
            "simulado": self.simulado,
            "prompt_version": version,
            "fragmentos_contexto": n_contexto,
            **{k: metricas.get(k, 0) for k in ("tokens_entrada", "tokens_salida", "tokens_razonamiento",
                                               "costo_usd", "ms_recuperacion", "ms_generacion", "ms_total")},
        }
        os.makedirs(os.path.dirname(self.ruta_consumo), exist_ok=True)
        with open(self.ruta_consumo, "a", encoding="utf-8") as f:
            f.write(json.dumps(fila) + "\n")
        evento("consumo_registrado", tokens_entrada=fila["tokens_entrada"], tokens_salida=fila["tokens_salida"],
               costo_usd=fila["costo_usd"])


def asegurar_citas(texto, fuentes_disponibles):
    """Garantiza que la respuesta cite al menos una fuente recuperada.
    Devuelve (respuesta, fuentes_citadas). Si el modelo no cito ninguna valida, se agrega la lista."""
    texto = texto.strip()
    if texto.startswith("No tengo información suficiente"):
        return texto, []
    citadas = []
    for f in fuentes_disponibles:
        if f in texto and f not in citadas:
            citadas.append(f)
    if not citadas:
        citadas = list(dict.fromkeys(fuentes_disponibles))
        texto += "\n\nFuentes: " + ", ".join(f"[{f}]" for f in citadas)
    return texto, citadas


def consultar(pregunta):
    """Atajo: consulta con el servicio configurado por entorno."""
    servicio = ServicioRAG()
    servicio.sincronizar_indice()
    return servicio.consultar(pregunta)


PREGUNTA_DEMO = "¿Qué documentos necesito tener vigentes para renovar el permiso de circulación?"


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description="Servicio RAG de FLOTAPP")
    sub = parser.add_subparsers(dest="comando")
    sub.add_parser("indexar", help="Crea o actualiza el indice (incremental)")
    p = sub.add_parser("preguntar", help="Hace una consulta de punta a punta")
    p.add_argument("pregunta", nargs="?", default=PREGUNTA_DEMO)
    sub.add_parser("prompts", help="Muestra el registro de versiones de prompt")
    args = parser.parse_args(argv)

    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")  # consolas de Windows
    configurar_logging()
    if args.comando == "prompts":
        from prompts import registro_versiones
        for fila in registro_versiones():
            print(*fila, sep=" | ")
        return 0

    servicio = ServicioRAG()
    resumen = servicio.sincronizar_indice()
    print(f"Modo: {servicio.modo} | indice: {resumen['total_chunks']} fragmentos "
          f"(nuevos {resumen['nuevos']}, actualizados {resumen['actualizados']}, "
          f"sin cambios {resumen['sin_cambios']}) en {resumen['ms']} ms")
    if args.comando == "indexar":
        return 0

    pregunta = getattr(args, "pregunta", PREGUNTA_DEMO)
    r = servicio.consultar(pregunta)
    print(f"\nRespuesta:\n{r.respuesta}\n\nFuentes: {r.fuentes}")
    m = r.metricas
    print(f"trace_id={r.trace_id} | recuperacion {m.get('ms_recuperacion', 0)} ms | generacion "
          f"{m.get('ms_generacion', 0)} ms | total {m['ms_total']} ms | costo US$ {m.get('costo_usd', 0):.6f}"
          f"{' (SIMULADO)' if servicio.simulado else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
