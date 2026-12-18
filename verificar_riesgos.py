"""Verifica la matriz de riesgos (riesgos.py), corre su evidencia y escribe docs/matriz_riesgos.md.

  python verificar_riesgos.py            # reglas + pruebas de evidencia + documento
  python verificar_riesgos.py --sin-pruebas   # solo reglas (rapido)
Sale con 1 si una regla falla o alguna prueba de evidencia no pasa.
"""
import os
import re
import subprocess
import sys

from riesgos import NIVELES, RIESGOS, inicial

RAIZ = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(RAIZ, "docs", "matriz_riesgos.md")
LIMITACIONES = os.path.join(RAIZ, "docs", "limitaciones.md")
CAMPOS = {"id", "riesgo", "probabilidad", "impacto", "mitigacion", "evidencia", "estado", "residual",
          "limitacion", "motivo_residual"}


def pruebas_existentes():
    salida = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=RAIZ,
                            capture_output=True, text=True).stdout
    return {linea.split("[")[0] for linea in salida.splitlines() if "::" in linea}


def reglas(riesgos, existentes, limitaciones_doc):
    errores = []
    if len(riesgos) < 6:
        errores.append(f"se piden al menos 6 riesgos, hay {len(riesgos)}")
    ids = [r["id"] for r in riesgos]
    if len(set(ids)) != len(ids):
        errores.append("ids repetidos")
    for r in riesgos:
        if set(r) != CAMPOS:
            errores.append(f"{r.get('id')}: campos {sorted(set(r) ^ CAMPOS)}")
            continue
        if not r["evidencia"]:
            errores.append(f"{r['id']}: sin evidencia ejecutable")
        for nodo in r["evidencia"]:
            if nodo not in existentes:
                errores.append(f"{r['id']}: la prueba {nodo} no existe")
        if r["residual"] not in NIVELES:
            errores.append(f"{r['id']}: residual desconocido {r['residual']}")
        elif NIVELES[r["residual"]] > NIVELES[inicial(r)]:
            errores.append(f"{r['id']}: el residual no puede superar al inicial")
        if r["limitacion"] and r["limitacion"] not in limitaciones_doc:
            errores.append(f"{r['id']}: {r['limitacion']} no esta en docs/limitaciones.md")
        if not r["motivo_residual"].strip():
            errores.append(f"{r['id']}: falta justificar el residual")
    return errores


def correr_evidencia(riesgos):
    nodos = sorted({n for r in riesgos for n in r["evidencia"]})
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:warnings", *nodos], cwd=RAIZ,
                          capture_output=True, text=True)
    fallidas = {m.split("[")[0] for m in re.findall(r"FAILED (\S+)", proc.stdout)}
    return proc.returncode == 0, fallidas, proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""


def documento(riesgos, fallidas, resumen):
    orden = sorted(riesgos, key=lambda r: (-NIVELES[r["residual"]], -NIVELES[inicial(r)], r["id"]))
    p = {1: "Baja", 2: "Media", 3: "Alta"}
    i = {1: "Bajo", 2: "Medio", 3: "Alto", 4: "Muy alto"}
    lineas = [
        "# Matriz de riesgos — FLOTAPP", "",
        "Generado por `python verificar_riesgos.py` desde `riesgos.py`. Ordenado por riesgo **residual** "
        "(el que queda con la mitigación funcionando). Cada mitigación tiene evidencia ejecutable "
        "(ids de pytest); las pruebas `test_limite_*` fijan una limitación declarada en "
        "[limitaciones.md](limitaciones.md).", "",
        f"Evidencia ejecutada: `{resumen}`", "",
        "| Id | Riesgo | Prob. | Impacto | Inicial | Mitigación | Estado | Residual | Por qué queda ese residual |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in orden:
        lim = f" ({r['limitacion']})" if r["limitacion"] else ""
        lineas.append(f"| {r['id']} | {r['riesgo']} | {p[r['probabilidad']]} | {i[r['impacto']]} | {inicial(r)} | "
                      f"{r['mitigacion']} | {r['estado']} | **{r['residual']}** | {r['motivo_residual']}{lim} |")
    lineas += ["", "## Evidencia por riesgo", ""]
    for r in orden:
        lineas.append(f"**{r['id']}**")
        for nodo in r["evidencia"]:
            lineas.append(f"- `{nodo}` — {'FALLA' if nodo in fallidas else 'pasa'}")
        lineas.append("")
    with open(DOC, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8")
    limitaciones = open(LIMITACIONES, encoding="utf-8").read() if os.path.exists(LIMITACIONES) else ""
    errores = reglas(RIESGOS, pruebas_existentes(), limitaciones)
    for e in errores:
        print("REGLA:", e)
    ok, fallidas, resumen = (True, set(), "no ejecutada") if "--sin-pruebas" in argv else correr_evidencia(RIESGOS)
    for n in sorted(fallidas):
        print("EVIDENCIA FALLA:", n)
    if "--sin-pruebas" not in argv:
        documento(RIESGOS, fallidas, resumen)
        print(f"escrito {os.path.relpath(DOC, RAIZ)}")
    print(f"{len(RIESGOS)} riesgos; reglas: {'OK' if not errores else 'FALLAN'}; evidencia: {resumen}")
    return 0 if ok and not errores else 1


if __name__ == "__main__":
    sys.exit(main())
