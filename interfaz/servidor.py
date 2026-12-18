"""Interfaz web de FLOTAPP: sirve index.html y reenvia /api/* a la API (API_URL). Solo biblioteca estandar.

El navegador nunca habla directo con la API: la interfaz la reenvia por la red interna de compose
(API_URL=http://api:8000), asi no hace falta abrir CORS ni exponer la API al navegador.

Uso:  python servidor.py [--host 0.0.0.0] [--puerto 8000]       (API_URL por entorno)
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
CARPETA = os.path.dirname(os.path.abspath(__file__))
MAX_CUERPO = 11 * 1024 * 1024  # un poco mas que el maximo de PDF de la API (10 MB)


class Manejador(BaseHTTPRequestHandler):
    server_version = "flotapp-interfaz"

    def _json(self, estado, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path == "/salud":
            return self._json(200, {"estado": "ok"})
        if self.path in ("/", "/index.html"):
            with open(os.path.join(CARPETA, "index.html"), "rb") as f:
                cuerpo = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            return self.wfile.write(cuerpo)
        if self.path.startswith("/api/"):
            return self._reenviar("GET")
        return self._json(404, {"codigo": "no_encontrado", "mensaje": "El recurso pedido no existe."})

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._reenviar("POST")
        return self._json(404, {"codigo": "no_encontrado", "mensaje": "El recurso pedido no existe."})

    def _reenviar(self, metodo):
        ruta = self.path[len("/api"):]
        if ".." in ruta:
            return self._json(400, {"codigo": "solicitud_invalida", "mensaje": "Ruta no permitida."})
        largo = int(self.headers.get("Content-Length") or 0)
        if largo > MAX_CUERPO:
            return self._json(413, {"codigo": "archivo_muy_grande", "mensaje": "El archivo es demasiado grande."})
        cuerpo = self.rfile.read(largo) if largo else None
        cabeceras = {"Content-Type": self.headers["Content-Type"]} if self.headers.get("Content-Type") else {}
        peticion = urllib.request.Request(API_URL + ruta, data=cuerpo, method=metodo, headers=cabeceras)
        try:
            with urllib.request.urlopen(peticion, timeout=120) as r:
                estado, tipo, datos = r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as error:  # 4xx/5xx de la API: se reenvian tal cual
            estado, tipo, datos = error.code, error.headers.get("Content-Type"), error.read()
        except (urllib.error.URLError, TimeoutError):
            return self._json(502, {"codigo": "api_no_disponible", "mensaje": "La API no responde. Intenta en unos segundos."})
        self.send_response(estado)
        self.send_header("Content-Type", tipo or "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, formato, *args):  # solo metodo, ruta y estado; nunca cuerpos
        sys.stderr.write(f"{self.command} {self.path.split('?')[0]} {args[1] if len(args) > 1 else ''}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--puerto", type=int, default=8000)
    args = parser.parse_args()
    print(f"Interfaz en http://{args.host}:{args.puerto} -> API {API_URL}", flush=True)
    ThreadingHTTPServer((args.host, args.puerto), Manejador).serve_forever()


if __name__ == "__main__":
    main()
