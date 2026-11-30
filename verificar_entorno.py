"""Verifica el entorno antes de ejecutar o entregar. Sale con codigo 1 si falta algo.

Uso:  python verificar_entorno.py
"""
import os
import sys
from importlib import metadata

from dotenv import load_dotenv

RAIZ = os.path.dirname(os.path.abspath(__file__))
PAQUETES = ["langchain-core", "langchain-chroma", "langgraph", "python-dotenv"]


def indice_con_datos(carpeta):
    return os.path.isdir(carpeta) and any(os.scandir(carpeta))


def main():
    load_dotenv(os.path.join(RAIZ, ".env"))
    faltas = []

    for paquete in PAQUETES:
        try:
            print(f"{paquete:<18} {metadata.version(paquete)}")
        except metadata.PackageNotFoundError:
            print(f"{paquete:<18} NO INSTALADO")
            faltas.append(paquete)

    hay_llave = bool(os.getenv("GEMINI_API_KEY"))
    print(f"{'GEMINI_API_KEY':<18} {'definida' if hay_llave else 'NO definida'}")  # nunca se muestra el valor
    if not hay_llave:
        faltas.append("GEMINI_API_KEY")

    carpeta = os.path.join(RAIZ, "indice", "real")
    ok = indice_con_datos(carpeta)
    print(f"{'indice (real)':<18} {'existe y tiene datos' if ok else 'no existe o esta vacio: ejecuta python src/servicio_rag.py indexar'}")
    if not ok:
        faltas.append("indice")

    print("\nEntorno OK" if not faltas else f"\nFalta: {', '.join(faltas)}")
    return 1 if faltas else 0


if __name__ == "__main__":
    sys.exit(main())
