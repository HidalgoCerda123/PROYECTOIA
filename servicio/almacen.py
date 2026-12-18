"""Lectura y escritura de los archivos de datos. Escritura atomica (temporal + reemplazo) y un cerrojo
de proceso: FastAPI atiende peticiones en varios hilos y dos escrituras simultaneas no deben pisarse."""
import json
import os
import threading

CERROJO = threading.RLock()


def leer_json(ruta, vacio):
    if not os.path.isfile(ruta):
        return vacio
    with open(ruta, encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            raise RuntimeError(f"Archivo de datos danado: {os.path.basename(ruta)}")


def escribir_json(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    os.replace(temporal, ruta)


def anexar_jsonl(ruta, registro):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with CERROJO, open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def leer_jsonl(ruta, ultimos=None):
    if not os.path.isfile(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        filas = [json.loads(l) for l in f if l.strip()]
    return filas[-ultimos:] if ultimos else filas


def escribir_bytes(ruta, contenido):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    temporal = ruta + ".tmp"
    with open(temporal, "wb") as f:
        f.write(contenido)
    os.replace(temporal, ruta)
