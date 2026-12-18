"""Ejecuta la matriz de pruebas (matriz_pruebas.py), comprueba sus reglas y escribe docs/matriz_pruebas.md.

  python ejecutar_matriz.py                 # TestClient, modo simulado, copia nueva de los datos de demostracion
  python ejecutar_matriz.py --url URL       # contra un servicio en marcha (recien levantado, con los datos demo
                                            # y su FLOTAPP_ADMIN_CLAVE en el entorno)

Reglas: >=4 escenarios con ids unicos; al menos uno valido, uno invalido y uno de borde (con su tecnica);
cada escenario cubre algun RF/CA que existe en docs/ficha.md; todos los RF de la ficha quedan cubiertos;
toda falla tiene su hallazgo explicado (causa: defecto, expectativa, limitacion o entorno).
Sale con codigo 0 solo si se cumplen todas.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime

RAIZ = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(RAIZ, "docs", "matriz_pruebas.md")
CAUSAS = {"defecto", "expectativa", "limitacion", "entorno"}


def huella(matriz):
    return hashlib.sha256(json.dumps(matriz, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def ids_de_la_ficha():
    with open(os.path.join(RAIZ, "docs", "ficha.md"), encoding="utf-8") as f:
        texto = f.read()
    return set(re.findall(r"\b(RF-\d+|RNF-\d+|CA-\d+)\b", texto))


def revisar_reglas(matriz, hallazgos):
    problemas = []
    if len(matriz) < 4:
        problemas.append(f"hay {len(matriz)} escenarios (minimo 4)")
    if len({e["id"] for e in matriz}) != len(matriz):
        problemas.append("ids repetidos")
    tipos = {e["tipo"] for e in matriz}
    for tipo in ("valido", "invalido", "borde"):
        if tipo not in tipos:
            problemas.append(f"falta un escenario {tipo}")
    if any(e["tipo"] == "borde" and not e.get("tecnica") for e in matriz):
        problemas.append("un escenario de borde no dice su tecnica")
    ficha = ids_de_la_ficha()
    for e in matriz:
        if not e["cubre"] or not set(e["cubre"]) <= ficha:
            problemas.append(f"{e['id']} cubre ids que no estan en la ficha: {e['cubre']}")
    sin_cubrir = {i for i in ficha if i.startswith("RF-")} - {c for e in matriz for c in e["cubre"]}
    if sin_cubrir:
        problemas.append(f"requerimientos sin escenario: {sorted(sin_cubrir)}")
    for id_, h in hallazgos.items():
        if h.get("causa") not in CAUSAS:
            problemas.append(f"hallazgo {id_} con causa invalida: {h.get('causa')}")
    return problemas


def _pdf(especificacion):
    sys.path.insert(0, os.path.join(RAIZ, "tests", "pdfs_demo"))
    from generar_pdfs import pdf_minimo
    def fecha(m):
        return date.fromordinal(date.today().toordinal() + int(m.group(1) or 0)).isoformat()
    lineas = [re.sub(r"\{hoy(?:\+(\d+))?\}", fecha, l) for l in especificacion["lineas"]]
    return especificacion["nombre"], pdf_minimo(lineas)


def enviar(cliente, peticion, sesiones):
    opciones = {"headers": sesiones[peticion.get("rol", "dueno")]}
    if "json" in peticion:
        opciones["json"] = peticion["json"]
    elif "archivo" in peticion:
        tipo = "image/png" if peticion["archivo"].endswith(".png") else "application/pdf"
        with open(os.path.join(RAIZ, peticion["archivo"]), "rb") as f:
            opciones["files"] = {"archivo": (os.path.basename(peticion["archivo"]), f.read(), tipo)}
    elif "pdf" in peticion:
        nombre, contenido = _pdf(peticion["pdf"])
        opciones["files"] = {"archivo": (nombre, contenido, "application/pdf")}
    ruta = peticion["ruta"]
    if "{borrador}" in ruta:  # confirma el borrador que dejo la peticion previa
        ruta = ruta.replace("{borrador}", ESTADO.get("borrador") or "000000000000")
    if "{aprobacion}" in ruta:
        ruta = ruta.replace("{aprobacion}", ESTADO.get("aprobacion") or "000000000000")
    r = cliente.request(peticion["metodo"], ruta, **opciones)
    try:
        cuerpo = r.json()
        if isinstance(cuerpo, dict):
            ESTADO["borrador"] = cuerpo.get("borrador_id") or ESTADO.get("borrador")
            ESTADO["aprobacion"] = (cuerpo.get("datos") or {}).get("aprobacion_id") or ESTADO.get("aprobacion")
    except ValueError:
        pass
    return r


ESTADO = {}  # ids que una peticion previa entrega a la siguiente (borrador, aprobacion)


def ejecutar(cliente, escenario, sesiones):
    ESTADO.clear()
    for previa in escenario.get("antes", []):
        enviar(cliente, previa, sesiones)
    r = enviar(cliente, escenario["peticion"], sesiones)
    try:
        visible = json.dumps(r.json(), ensure_ascii=False)
    except ValueError:
        visible = r.text
    esperado = escenario["esperado"]
    ok = r.status_code == esperado["estado"] and esperado["contiene"] in visible
    return ok, r.status_code, visible


def _cliente(url):
    if url:
        import httpx2
        cliente = httpx2.Client(base_url=url, timeout=60)
        try:
            modelo = cliente.get("/salud").json().get("modelo_activo", "?")
        except (httpx2.HTTPError, ValueError):
            modelo = "?"
        return cliente, f"HTTP real en {url} (modelo {modelo})"
    temporal = tempfile.mkdtemp(prefix="flotapp_matriz_")
    shutil.copy(os.path.join(RAIZ, "tests", "datos_demo.json"), os.path.join(temporal, "flotapp.json"))
    os.environ.update(FLOTAPP_MODO="simulado", FLOTAPP_DATOS=os.path.join(temporal, "flotapp.json"),
                      FLOTAPP_SUPERVISION=os.path.join(temporal, "supervision.sqlite"),
                      FLOTAPP_ADMIN_USUARIO="admin", FLOTAPP_ADMIN_CLAVE=secrets.token_urlsafe(16))
    from fastapi.testclient import TestClient
    from servicio.main import app
    return TestClient(app, raise_server_exceptions=False), "TestClient (modo simulado, copia nueva de los datos demo)"


def _commit():
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True)
    return r.stdout.strip() or "desconocido"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    from matriz_pruebas import HALLAZGOS, MATRIZ

    from casos import abrir_sesiones

    problemas = revisar_reglas(MATRIZ, HALLAZGOS)
    cliente, servicio = _cliente(args.url)
    sesiones = abrir_sesiones(cliente)
    filas, sin_explicar, pasan = [], [], 0
    for e in MATRIZ:
        ok, estado, visible = ejecutar(cliente, e, sesiones)
        pasan += ok
        h = HALLAZGOS.get(e["id"])
        if ok:
            resultado, decision = "PASA", "—"
        elif h:
            resultado, decision = f"FALLA ({h['causa']})", f"{h['explicacion']} Decisión: {h['decision']}"
        else:
            resultado, decision = "FALLA (sin explicar)", f"recibido {estado}: {visible[:120]}"
            sin_explicar.append(e["id"])
        print(f"{'PASA ' if ok else 'FALLA'} {e['id']} [{e['tipo']}] esperado {e['esperado']['estado']}, "
              f"recibido {estado}  {e['escenario']}")
        filas.append(f"| {e['id']} | {e['tipo']}{' (' + e['tecnica'] + ')' if e.get('tecnica') else ''} | "
                     f"{e['escenario']} | {', '.join(e['cubre'])} | {e['esperado']['estado']} · `{e['esperado']['contiene']}` | "
                     f"{estado} | {resultado} | {decision} |")
    if sin_explicar:
        problemas.append(f"fallas sin hallazgo explicado: {sin_explicar}")

    texto = "\n".join([
        "# Matriz de pruebas",
        "",
        "Generado por `python ejecutar_matriz.py`; no se edita a mano. Escenarios en `matriz_pruebas.py`, "
        "requerimientos en `docs/ficha.md`.",
        "",
        f"- Fecha: {datetime.now().isoformat(timespec='minutes')} · Commit: {_commit()} · Huella de la matriz: `{huella(MATRIZ)}`",
        f"- Servicio probado: {servicio}",
        f"- Resultado: {pasan} de {len(MATRIZ)} escenarios cumplen lo esperado"
        + (f"; {len(MATRIZ) - pasan} fallas, todas explicadas" if pasan < len(MATRIZ) and not sin_explicar else ""),
        f"- Reglas de la matriz: {'todas cumplidas' if not problemas else '; '.join(problemas)}",
        "",
        "| Id | Tipo | Escenario | Cubre | Esperado | Recibido | Resultado | Hallazgo y decisión |",
        "|---|---|---|---|---|---|---|---|",
        *filas,
        "",
    ])
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(texto)
    print(f"\n{pasan} de {len(MATRIZ)} escenarios cumplen; reglas: {'OK' if not problemas else problemas}")
    print("Registro escrito en docs/matriz_pruebas.md")
    return 0 if not problemas else 1


if __name__ == "__main__":
    sys.exit(main())
