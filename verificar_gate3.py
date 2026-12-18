"""Corre toda la evidencia del Gate 3, la puntua con rubrica_gate3.py y escribe docs/gate3.md.

  python verificar_gate3.py               # todo menos Docker (las comprobaciones de Docker quedan "no ejecutada")
  python verificar_gate3.py --con-docker  # ademas levanta el stack con verificar_stack.py (puertos 8100/8180)

No reescribe docs/registro_pruebas.md ni docs/matriz_pruebas.md (guardan la corrida con Gemini real): los lee.
Sale con 0 solo si el puntaje llega al umbral y se cumplen todos los no compensables propuestos.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime

from rubrica_gate3 import CRITERIOS, NO_COMPENSABLES, UMBRAL, nota

RAIZ = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(RAIZ, "docs", "gate3.md")
PALABRAS_POR_MINUTO = 130
ENTREGABLES = ["servicio/main.py", "interfaz/index.html", "interfaz/servidor.py", "Dockerfile", "compose.yaml",
               ".env.example", "README.md", "docs/ficha.md", "docs/decisiones.md", "docs/limitaciones.md",
               "docs/matriz_pruebas.md", "docs/matriz_riesgos.md", "docs/registro_pruebas.md",
               "docs/demo_respaldo.md", "docs/defensa.md", "ensayo_demo.py", "rubrica_gate3.py",
               "servicio/usuarios.py", "servicio/recordatorios.py", "servicio/calendario_legal.py", "servicio/ics.py",
               "interfaz/manifest.webmanifest", "interfaz/sw.js", "corpus/calendario_vencimientos.md"]


def leer(ruta):
    completa = os.path.join(RAIZ, ruta)
    return open(completa, encoding="utf-8").read() if os.path.exists(completa) else ""


def correr(*args, timeout=900):
    p = subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    salida = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode == 0, salida[-1] if salida else ""


class Pytest:
    """Una sola corrida de la suite; los resultados por nodo sirven a varias comprobaciones."""

    def __init__(self):
        xml = os.path.join(tempfile.mkdtemp(), "r.xml")
        self.ok, self.resumen = correr("-m", "pytest", "-q", "-p", "no:warnings", f"--junitxml={xml}")
        self.nodos = {}
        for caso in ET.parse(xml).getroot().iter("testcase"):
            modulo = caso.get("classname").replace(".", "/") + ".py"
            nodo = f"{modulo}::{caso.get('name').split('[')[0]}"
            fallo = any(h.tag in ("failure", "error") for h in caso)
            self.nodos[nodo] = self.nodos.get(nodo, True) and not fallo

    def archivo(self, nombre):
        resultados = [ok for nodo, ok in self.nodos.items() if nodo.startswith(f"tests/{nombre}::")]
        return bool(resultados) and all(resultados), f"{sum(resultados)}/{len(resultados)} pruebas de {nombre}"


def defensa():
    texto = leer("docs/defensa.md")
    errores, partes = [], []
    for titulo, minutos, cuerpo in re.findall(r"^## (.+?) \((\d+) min\)\n(.*?)(?=^## |\Z)", texto, re.M | re.S):
        if titulo == "Demo":
            pasos = set(re.findall(r"PASO-\d", cuerpo))
            if len(pasos) != 7:
                errores.append(f"la demo nombra {len(pasos)} pasos, no 7")
            continue
        palabras = len(re.findall(r"\w+", cuerpo))
        objetivo = int(minutos) * PALABRAS_POR_MINUTO
        partes.append(f"{titulo} {palabras}/{objetivo}")
        if abs(palabras - objetivo) > 0.2 * objetivo:
            errores.append(f"{titulo}: {palabras} palabras, objetivo {objetivo}")
    minutos_total = sum(int(m) for m in re.findall(r"^## .+? \((\d+) min\)", texto, re.M))
    if minutos_total != 8:
        errores.append(f"el guion suma {minutos_total} min, no 8")
    fuentes = leer("docs/decisiones.md") + leer("docs/limitaciones.md") + leer("riesgos.py") + leer("ensayo_demo.py")
    for i in sorted(set(re.findall(r"\b(?:D|LIM|R)-\d\d\b|PASO-\d", texto))):
        if i not in fuentes:
            errores.append(f"{i} no existe en docs/riesgos/demo")
    return not errores, "; ".join(errores) or "palabras " + ", ".join(partes)


def construir(con_docker):
    print("pytest (suite completa)…", flush=True)
    pt = Pytest()
    registro, matriz = leer("docs/registro_pruebas.md"), leer("docs/matriz_pruebas.md")
    c = {}

    def agregar(nombre, funcion):
        print(f"{nombre}…", flush=True)
        c[nombre] = funcion()

    agregar("pytest", lambda: (pt.ok, pt.resumen))
    agregar("ficha", lambda: (len(set(re.findall(r"RF-\d\d", leer("docs/ficha.md")))) >= 3
                              and len(set(re.findall(r"CA-\d\d", leer("docs/ficha.md")))) >= 5,
                              "RF y CA en docs/ficha.md"))
    agregar("arquitectura", lambda: (bool(leer("docs/desicion-arquitectura.md"))
                                     and os.path.exists(os.path.join(RAIZ, "docs", "diagrama_arquitectura_miniapp.png")),
                                     "docs/desicion-arquitectura.md + diagrama"))
    agregar("decisiones", lambda: (len(set(re.findall(r"### D-\d\d", leer("docs/decisiones.md")))) >= 5,
                                   f"{len(set(re.findall(r'### D-\d\d', leer('docs/decisiones.md'))))} decisiones"))
    agregar("limitaciones", lambda: (len(set(re.findall(r"\| LIM-\d\d", leer("docs/limitaciones.md")))) >= 5,
                                     f"{len(set(re.findall(r'[|] LIM-[0-9][0-9]', leer('docs/limitaciones.md'))))} limitaciones"))
    agregar("pruebas_api", lambda: pt.archivo("test_api.py"))
    agregar("pruebas_funciones", lambda: pt.archivo("test_funciones.py"))
    agregar("pruebas_rag", lambda: (pt.archivo("test_rag.py")[0] and pt.archivo("test_gate2.py")[0],
                                    pt.archivo("test_rag.py")[1] + ", " + pt.archivo("test_gate2.py")[1]))
    agregar("pruebas_seguridad", lambda: pt.archivo("test_seguridad.py"))
    agregar("registro_casos", lambda: (bool(re.search(r"\*\*PASA\*\* \((\d+)/\1 casos\)", registro)),
                                       (re.search(r"Resultado: (.+)", registro) or [None, "sin registro"])[1]))
    agregar("matriz", lambda: (bool(re.search(r"Resultado: (\d+) de \1 escenarios", matriz))
                               and "todas cumplidas" in matriz and pt.archivo("test_matriz.py")[0],
                               (re.search(r"Resultado: (.+)", matriz) or [None, "sin matriz"])[1]))
    agregar("corrida_real", lambda: ("(modelo real)" in registro and "(modelo real)" in matriz,
                                     "casos y matriz registrados contra Gemini real"))
    agregar("trazabilidad", lambda: (pt.nodos.get(
        "tests/test_api.py::test_cada_respuesta_trae_trace_id_y_el_log_no_guarda_la_pregunta", False)
        and pt.nodos.get("tests/test_rag.py::test_un_solo_trace_id_en_todas_las_etapas_y_consumo_registrado", False),
        "trace_id en respuesta, logs y consumo"))
    agregar("riesgos", lambda: correr("verificar_riesgos.py"))
    agregar("secretos", lambda: correr("buscar_secretos.py"))
    agregar("dockerfile_api", lambda: correr("verificar_dockerfile.py", "Dockerfile"))
    agregar("dockerfile_interfaz", lambda: correr("verificar_dockerfile.py", "interfaz/Dockerfile"))
    agregar("compose", lambda: ("service_healthy" in leer("compose.yaml") and "HEALTHCHECK" in leer("Dockerfile")
                                and "recordatorios:" in leer("compose.yaml")
                                and "GEMINI_API_KEY=" not in leer("Dockerfile"),
                                "api + interfaz + recordatorios, healthcheck y depends_on healthy, secretos solo por entorno"))
    agregar("readme", lambda: correr("verificar_readme.py"))
    agregar("demo", lambda: correr("ensayo_demo.py"))
    agregar("respaldo", lambda: ("PASO-7" in leer("docs/demo_respaldo.md") and "NO CUMPLE" not in leer("docs/demo_respaldo.md"),
                                 "docs/demo_respaldo.md con los 7 pasos"))
    agregar("defensa", defensa)
    faltan = [e for e in ENTREGABLES if not os.path.exists(os.path.join(RAIZ, e))]
    agregar("entregables", lambda: (not faltan, "faltan " + ", ".join(faltan) if faltan else f"{len(ENTREGABLES)} archivos"))
    if con_docker:
        agregar("stack", lambda: correr("verificar_stack.py", timeout=900))
    else:
        c["stack"] = (None, "no ejecutada (usar --con-docker)")
    return c, pt


def puntuar(c, pt):
    filas, total = [], 0.0
    for cid, nombre, peso, nombres in CRITERIOS:
        cumplen = sum(c[n][0] is True for n in nombres)
        puntos = peso * cumplen / len(nombres)
        total += puntos
        filas.append((cid, nombre, peso, puntos, nombres))
    nc = []
    for nid, nombre, requisitos in NO_COMPENSABLES:
        estados = [pt.nodos.get(r[5:]) if r.startswith("nodo:") else c[r][0] for r in requisitos]
        nc.append((nid, nombre, None if None in estados else all(estados)))
    return filas, round(total, 1), nc


def escribir(c, filas, total, nc, con_docker):
    marca = {True: "cumple", False: "**NO cumple**", None: "no ejecutada"}
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    sucio = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    aprueba = total >= UMBRAL and all(e is True for _, _, e in nc)
    lineas = [
        "# Gate 3 — autoevaluación con evidencia", "",
        "Generado por `python verificar_gate3.py" + (" --con-docker" if con_docker else "") + "`; no se edita a mano. "
        "Puntaje = peso × (comprobaciones que pasan / comprobaciones del criterio). Es una autoevaluación de la "
        "evidencia: la demo y la defensa se evalúan en vivo.", "",
        f"- Fecha: {datetime.now():%Y-%m-%dT%H:%M} · Commit: {commit}{' (con cambios sin commitear)' if sucio else ''}",
        f"- **Puntaje: {total} / 100** (umbral {UMBRAL}) · nota estimada **{nota(total)}**",
        f"- No compensables (propuesta): {sum(e is True for _, _, e in nc)} de {len(nc)} cumplen",
        f"- Resultado: **{'APRUEBA' if aprueba else 'NO APRUEBA'}** según esta autoevaluación", "",
        "## Criterios", "",
        "| Criterio | Peso | Puntaje | Comprobaciones |", "|---|---|---|---|",
    ]
    for cid, nombre, peso, puntos, nombres in filas:
        detalle = ", ".join(f"{n} {'✔' if c[n][0] else ('—' if c[n][0] is None else '✘')}" for n in nombres)
        lineas.append(f"| {cid} {nombre} | {peso} | {puntos:.1f} | {detalle} |")
    lineas += ["", "## No compensables (propuestos)", "",
               "Los oficiales viven en el `rubrica_gate3.py` del curso, que no está en este repositorio: "
               "contrastar antes de entregar.", "", "| Id | Condición | Estado |", "|---|---|---|"]
    lineas += [f"| {nid} | {nombre} | {marca[e]} |" for nid, nombre, e in nc]
    lineas += ["", "## Detalle de cada comprobación", "", "| Comprobación | Estado | Salida |", "|---|---|---|"]
    lineas += [f"| {n} | {marca[ok]} | {detalle.replace('|', '/')} |" for n, (ok, detalle) in sorted(c.items())]
    lineas += ["", "## Pendiente (no automatizable)", "",
               "- Presentación ejecutiva (diapositivas) y ensayo hablado del guion de [defensa.md](defensa.md) con cronómetro.",
               "- Verificación cruzada / prueba de transferencia con otra persona siguiendo el README desde cero.",
               "- Contrastar los no compensables con la rúbrica oficial del curso."]
    with open(DOC, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    return aprueba


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--con-docker", action="store_true")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    c, pt = construir(args.con_docker)
    filas, total, nc = puntuar(c, pt)
    aprueba = escribir(c, filas, total, nc, args.con_docker)
    print()
    for n, (ok, detalle) in sorted(c.items()):
        print(f"{'OK   ' if ok else ('---  ' if ok is None else 'FALLA')} {n}: {detalle}")
    for nid, nombre, e in nc:
        print(f"{nid}: {'cumple' if e else ('no ejecutada' if e is None else 'NO CUMPLE')} — {nombre}")
    print(f"Puntaje {total}/100, nota estimada {nota(total)} -> {'APRUEBA' if aprueba else 'NO APRUEBA'}; "
          f"escrito {os.path.relpath(DOC, RAIZ)}")
    return 0 if aprueba else 1


if __name__ == "__main__":
    sys.exit(main())
