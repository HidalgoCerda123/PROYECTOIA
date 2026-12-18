"""Comprueba que el README sirve para arrancar FLOTAPP desde cero.

Reglas: las 10 secciones en orden; cada `python archivo.py` y cada enlace local apunta a algo que existe;
cada variable de .env.example esta explicada; cada ruta de la API existe en servicio/main.py; sin secretos.
  python verificar_readme.py      -> sale con 1 si alguna regla falla
"""
import os
import re
import sys

import buscar_secretos

RAIZ = os.path.dirname(os.path.abspath(__file__))
SECCIONES = ["Requisitos", "Instalación", "Configuración", "Cómo arrancar", "Cómo comprobar",
             "Pruebas", "Decisiones", "Limitaciones", "Estructura", "Problemas frecuentes"]


def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as f:
        return f.read()


def reglas(texto):
    errores = []
    titulos = re.findall(r"^## \d+\. (.+)$", texto, re.MULTILINE)
    if len(titulos) != len(SECCIONES) or not all(t.startswith(s) for t, s in zip(titulos, SECCIONES)):
        errores.append(f"secciones esperadas {SECCIONES}, encontradas {titulos}")
    for script in sorted(set(re.findall(r"python\s+([\w/\\.-]+\.py)", texto))):
        if not os.path.isfile(os.path.join(RAIZ, script.replace("\\", "/"))):
            errores.append(f"el comando usa {script}, que no existe")
    for enlace in sorted(set(re.findall(r"\]\(([^)#]+)\)", texto))):
        if not enlace.startswith("http") and not os.path.exists(os.path.join(RAIZ, enlace)):
            errores.append(f"enlace roto: {enlace}")
    for var in re.findall(r"^([A-Z_]+)=", leer(".env.example"), re.MULTILINE):
        if var not in texto:
            errores.append(f"la variable {var} de .env.example no se explica")
    rutas_api = set(re.findall(r'@app\.\w+\("([^"]+)"', leer("servicio/main.py")))
    rutas_api = {re.sub(r"\{\w+\}", "{}", r) for r in rutas_api}
    for ruta in re.findall(r"`(?:GET|POST|PUT|DELETE) (/[^` ?]*)[^`]*`", texto):
        if re.sub(r"\{\w+\}", "{}", ruta) not in rutas_api:
            errores.append(f"el README documenta {ruta}, que la API no tiene")
    for ids, doc in (("D", "docs/decisiones.md"), ("LIM", "docs/limitaciones.md")):
        destino = leer(doc)
        for i in sorted(set(re.findall(rf"\b{ids}-\d\d\b", texto))):
            if i not in destino:
                errores.append(f"{i} no existe en {doc}")
    if buscar_secretos.buscar(["README.md"]):
        errores.append("el README contiene algo que parece un secreto")
    return errores


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    errores = reglas(leer("README.md"))
    for e in errores:
        print("FALLA:", e)
    print(f"README: {'OK' if not errores else f'{len(errores)} fallas'}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
