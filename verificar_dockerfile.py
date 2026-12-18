"""Comprueba 7 reglas de un Dockerfile sin construir la imagen. Sale con codigo 0 solo si se cumplen todas.

  python verificar_dockerfile.py                       # Dockerfile de la API
  python verificar_dockerfile.py interfaz/Dockerfile   # Dockerfile de la interfaz
"""
import os
import re
import sys

PATRON_SECRETO = re.compile(r"KEY|TOKEN|SECRET|PASSWORD", re.IGNORECASE)
IGNORAR_OBLIGATORIO = [".env", ".git"]
ENTORNOS = [".venv", "venv"]


def instrucciones(texto):
    """[(INSTRUCCION, argumentos)] uniendo lineas continuadas con '\\' y quitando comentarios."""
    lineas, actual = [], ""
    for linea in texto.splitlines():
        if linea.strip().startswith("#") and not actual:
            continue
        actual += linea.rstrip("\\").strip() + " "
        if not linea.rstrip().endswith("\\"):
            if actual.strip():
                partes = actual.strip().split(None, 1)
                lineas.append((partes[0].upper(), partes[1] if len(partes) > 1 else ""))
            actual = ""
    return lineas


def reglas(ruta):
    with open(ruta, encoding="utf-8") as f:
        ins = instrucciones(f.read())
    nombres = [i for i, _ in ins]
    resultados = []

    base = next((a for i, a in ins if i == "FROM"), "")
    etiqueta = base.split(":", 1)[1] if ":" in base else ""
    resultados.append(("base con version fija", bool(etiqueta) and "latest" not in etiqueta, base))

    instalar = [n for n, (i, a) in enumerate(ins) if i == "RUN" and "pip install" in a]
    copias_codigo = [n for n, (i, a) in enumerate(ins) if i == "COPY" and "requirements" not in a and "constraints" not in a]
    if instalar:
        ok = all(n > instalar[0] for n in copias_codigo)
        detalle = "pip install antes de copiar el codigo" if ok else "se copia codigo antes de instalar dependencias"
    else:
        ok, detalle = True, "sin dependencias que instalar (solo biblioteca estandar)"
    resultados.append(("dependencias antes del codigo", ok, detalle))

    cmd = next((a for i, a in reversed(ins) if i in ("CMD", "ENTRYPOINT")), "")
    resultados.append(("arranque escucha en 0.0.0.0", "0.0.0.0" in cmd, cmd))

    usuario = next((a for i, a in reversed(ins) if i == "USER"), "")
    resultados.append(("usuario sin privilegios", bool(usuario) and usuario.split(":")[0] not in ("root", "0"),
                       usuario or "sin USER: corre como root"))

    resultados.append(("HEALTHCHECK", "HEALTHCHECK" in nombres, "presente" if "HEALTHCHECK" in nombres else "falta"))

    sospechosos = [a for i, a in ins if i in ("ENV", "ARG") and PATRON_SECRETO.search(a)]
    resultados.append(("sin secretos en ENV/ARG", not sospechosos, "; ".join(sospechosos) or "ninguno"))

    ignorar = os.path.join(os.path.dirname(os.path.abspath(ruta)), ".dockerignore")
    entradas = set()
    if os.path.isfile(ignorar):
        with open(ignorar, encoding="utf-8") as f:
            entradas = {l.strip().rstrip("/") for l in f if l.strip() and not l.startswith("#")}
    faltan = [e for e in IGNORAR_OBLIGATORIO if e not in entradas]
    if not entradas & set(ENTORNOS):
        faltan.append(".venv/venv")
    resultados.append((".dockerignore con .env, .git y el entorno", not faltan,
                       "completo" if not faltan else "falta: " + ", ".join(faltan)))
    return resultados


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    ruta = argv[0] if argv else "Dockerfile"
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.path.isfile(ruta):
        print(f"No existe {ruta}")
        return 1
    resultados = reglas(ruta)
    for nombre, ok, detalle in resultados:
        print(f"{'OK   ' if ok else 'FALLA'} {nombre}: {detalle}")
    cumplidas = sum(ok for _, ok, _ in resultados)
    print(f"{ruta}: {cumplidas} de {len(resultados)} reglas cumplidas")
    return 0 if cumplidas == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
