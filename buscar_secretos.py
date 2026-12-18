"""Busca secretos en los archivos que git sube (o en las rutas dadas). Sale con codigo 1 si encuentra alguno.

  python buscar_secretos.py               # todos los archivos versionados o por versionar (respeta .gitignore)
  python buscar_secretos.py README.md     # solo esos archivos
Nunca imprime el secreto completo: solo archivo, linea y los primeros caracteres.
"""
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))

PATRONES = [
    ("llave de Google/Gemini", re.compile(r"AIza[0-9A-Za-z_\-]{30,}")),
    ("llave de Google/Gemini (formato AQ.)", re.compile(r"\bAQ\.[0-9A-Za-z_.\-]{30,}")),
    ("llave tipo sk-", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("asignacion de secreto", re.compile(
        r"\b[A-Z0-9_]*(?:API_KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*\s*[=:]\s*['\"]?([A-Za-z0-9_.\-/+]{16,})")),
]
VALORES_DE_EJEMPLO = {"tu_llave_aqui", "xxxxxxxxxxxxxxxxxxxx"}


def es_ejemplo(valor):
    """Marcadores de documentacion, no secretos: 'AIza...tu_llave_real', 'tu_llave_aqui', 'xxxx'."""
    return valor in VALORES_DE_EJEMPLO or "..." in valor or "tu_" in valor.lower() or set(valor.lower()) <= {"x", "."}
BINARIOS = (".png", ".jpg", ".jpeg", ".pdf", ".sqlite3", ".sqlite", ".bin", ".ico")


def archivos_del_repo():
    salida = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=RAIZ,
                            capture_output=True, text=True, check=True).stdout
    return [l for l in salida.splitlines() if l and not l.lower().endswith(BINARIOS)]


def buscar(rutas):
    hallazgos = []
    for ruta in rutas:
        completa = ruta if os.path.isabs(ruta) else os.path.join(RAIZ, ruta)
        if not os.path.isfile(completa):
            continue
        with open(completa, encoding="utf-8", errors="ignore") as f:
            for n, linea in enumerate(f, start=1):
                for nombre, patron in PATRONES:
                    m = patron.search(linea)
                    if not m:
                        continue
                    valor = m.group(m.lastindex or 0)
                    if es_ejemplo(valor) or os.path.basename(ruta) == "buscar_secretos.py":
                        continue
                    hallazgos.append((ruta, n, nombre, valor[:6] + "…"))
    return hallazgos


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8")
    rutas = argv or archivos_del_repo()
    hallazgos = buscar(rutas)
    for ruta, n, nombre, inicio in hallazgos:
        print(f"POSIBLE SECRETO {ruta}:{n} ({nombre}): {inicio}")
    print(f"{len(rutas)} archivos revisados, {len(hallazgos)} posibles secretos")
    return 1 if hallazgos else 0


if __name__ == "__main__":
    sys.exit(main())
