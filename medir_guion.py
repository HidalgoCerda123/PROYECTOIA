"""Mide el guion de la defensa (docs/defensa.md) contra el repositorio.

  python medir_guion.py

Comprueba:
  1. Bloques y minutos: Problema 1, Arquitectura 2, Riesgos 2, Demo 2, Cierre 1 (8 en total), y que cada bloque
     hablado tenga unas 130 palabras por minuto (tolerancia del 20 %).
  2. Cifras dichas en palabras ("ciento setenta y cinco pruebas automáticas", "cuarenta casos HTTP", ...) contra
     las reales: pruebas que recoge pytest, casos de casos.py, escenarios de matriz_pruebas.py, riesgos de riesgos.py.
  3. Que cada id citado exista: D-xx en docs/decisiones.md, LIM-xx en docs/limitaciones.md, R-xx en riesgos.py.
  4. Que la demo liste los mismos 7 pasos (PASO-1..PASO-7, en orden) que ensayo_demo.py.

verificar_gate3.py usa medir() de este archivo: hay una sola fuente para la medición del guion.
Sale con 0 si todo calza.
"""
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
GUION = os.path.join(RAIZ, "docs", "defensa.md")
PALABRAS_POR_MINUTO = 130
TOLERANCIA = 0.2
BLOQUES = {"Problema": 1, "Arquitectura": 2, "Riesgos": 2, "Demo": 2, "Cierre": 1}  # lo que pide la defensa

UNIDADES = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
            "dieciséis": 16, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
            "veintiún": 21, "veintiuno": 21, "veintiuna": 21, "veintidós": 22, "veintidos": 22, "veintitrés": 23,
            "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiséis": 26, "veintiseis": 26,
            "veintisiete": 27, "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40,
            "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100,
            "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300,
            "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600, "setecientos": 700, "ochocientos": 800,
            "novecientos": 900}

# frase que sigue a la cifra en el guion -> nombre de la cifra real
CIFRAS = {r"pruebas automáticas": "pruebas", r"casos HTTP": "casos", r"escenarios": "escenarios",
          r"riesgos": "riesgos"}


def leer(ruta):
    completa = os.path.join(RAIZ, ruta)
    return open(completa, encoding="utf-8").read() if os.path.exists(completa) else ""


def numero(palabras):
    """Lee la cifra escrita justo antes de una frase: ['una', 'matriz', 'de', 'diecisiete'] -> 17.
    Recorre hacia atrás mientras encuentre palabras de número (o 'y' entre ellas). None si no hay cifra."""
    tomadas = []
    for p in reversed(palabras):
        p = p.lower()
        if p.isdigit():
            return int(p) if not tomadas else None
        if p in UNIDADES or (p == "y" and tomadas):
            tomadas.append(p)
        else:
            break
    while tomadas and tomadas[-1] == "y":
        tomadas.pop()
    return sum(UNIDADES[p] for p in tomadas if p != "y") if tomadas else None


def bloques(texto):
    """[(titulo, minutos, cuerpo)] de los encabezados '## Titulo (N min)'."""
    return [(t, int(m), c) for t, m, c in re.findall(r"^## (.+?) \((\d+) min\)\n(.*?)(?=^## |\Z)", texto, re.M | re.S)]


def cifras_dichas(texto):
    """{'pruebas': [175], 'riesgos': [14, 14], ...} con todas las veces que el guion dice cada cifra."""
    dichas = {}
    for frase, nombre in CIFRAS.items():
        for m in re.finditer(r"\b" + frase + r"\b", texto):
            valor = numero(re.findall(r"[\wáéíóúñ]+", texto[max(0, m.start() - 80):m.start()]))
            if valor is not None:
                dichas.setdefault(nombre, []).append(valor)
    return dichas


def contar_pruebas():
    p = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:warnings"], cwd=RAIZ,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"(\d+) tests? collected", p.stdout)
    return int(m.group(1)) if m else None


def cifras_reales(pruebas=None):
    sys.path.insert(0, RAIZ)
    import casos
    import matriz_pruebas
    import riesgos
    return {"pruebas": pruebas if pruebas is not None else contar_pruebas(), "casos": len(casos.CASOS),
            "escenarios": len(matriz_pruebas.MATRIZ), "riesgos": len(riesgos.RIESGOS)}


def ids_existentes():
    sys.path.insert(0, RAIZ)
    import riesgos
    return (set(re.findall(r"^### (D-\d\d)", leer("docs/decisiones.md"), re.M))
            | set(re.findall(r"^\| (LIM-\d\d)", leer("docs/limitaciones.md"), re.M))
            | {r["id"] for r in riesgos.RIESGOS})


def pasos_ensayo():
    sys.path.insert(0, RAIZ)
    import ensayo_demo
    return [p["id"] for p in ensayo_demo.PASOS]


def medir(texto=None, pruebas=None):
    """Devuelve (ok, errores, detalle). `pruebas` permite pasar el total ya conocido y no volver a contarlo."""
    texto = leer("docs/defensa.md") if texto is None else texto
    errores, detalle = [], []
    encontrados = bloques(texto)

    titulos = [t for t, _, _ in encontrados]
    if titulos != list(BLOQUES):
        errores.append(f"bloques {titulos}, se esperaban {list(BLOQUES)}")
    for titulo, minutos, cuerpo in encontrados:
        if BLOQUES.get(titulo) not in (None, minutos):
            errores.append(f"{titulo}: {minutos} min, la defensa le da {BLOQUES[titulo]}")
        if titulo == "Demo":
            continue
        palabras = len(re.findall(r"\w+", cuerpo))
        objetivo = minutos * PALABRAS_POR_MINUTO
        detalle.append(f"{titulo} {palabras}/{objetivo} palabras")
        if abs(palabras - objetivo) > TOLERANCIA * objetivo:
            errores.append(f"{titulo}: {palabras} palabras, objetivo {objetivo} (±{int(TOLERANCIA * 100)} %)")
    total = sum(m for _, m, _ in encontrados)
    if total != 8:
        errores.append(f"el guion suma {total} min, no 8")

    hablado = "\n".join(c for _, _, c in encontrados)
    reales = cifras_reales(pruebas)
    for nombre, valores in sorted(cifras_dichas(hablado).items()):
        for v in sorted(set(valores)):
            if v != reales[nombre]:
                errores.append(f"el guion dice {v} {nombre}, en el repositorio hay {reales[nombre]}")
        detalle.append(f"{nombre} {valores[0]}={reales[nombre]}")

    existentes = ids_existentes()
    for i in sorted(set(re.findall(r"\b(?:D|LIM|R)-\d\d\b", texto))):
        if i not in existentes:
            errores.append(f"{i} no existe en decisiones, limitaciones ni riesgos")

    demo = next((c for t, _, c in encontrados if t == "Demo"), "")
    dichos = list(dict.fromkeys(re.findall(r"PASO-\d+", demo)))
    if dichos != pasos_ensayo():
        errores.append(f"la demo lista {dichos}, ensayo_demo.py tiene {pasos_ensayo()}")
    else:
        detalle.append(f"demo {len(dichos)} pasos = ensayo_demo.py")
    return not errores, errores, detalle


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ok, errores, detalle = medir()
    for d in detalle:
        print("OK   ", d)
    for e in errores:
        print("FALLA", e)
    print("Guion: " + ("calza con el repositorio" if ok else f"{len(errores)} diferencias"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
