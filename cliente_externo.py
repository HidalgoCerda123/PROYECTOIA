"""Ejecuta la tabla de casos (casos.py) contra el servicio EN MARCHA, por HTTP real, con httpx2.

1) En otra terminal, desde la raiz y con el entorno activo (PowerShell):
     copy tests\\datos_demo.json data\\demo.json
     $env:FLOTAPP_MODO="simulado"; $env:FLOTAPP_DATOS="data/demo.json"; uvicorn servicio.main:app --port 8000
2) Aqui:  python cliente_externo.py [--url http://127.0.0.1:8000]
Sale con codigo 0 solo si todos los casos pasan.
"""
import argparse
import sys

import httpx2

from casos import CASOS, ejecutar_caso


def ejecutar_todos(url):
    resultados = []
    with httpx2.Client(base_url=url, timeout=60) as cliente:
        for caso in CASOS:
            try:
                ok, estado, cuerpo = ejecutar_caso(cliente, caso)
            except httpx2.HTTPError as error:
                ok, estado, cuerpo = False, 0, f"sin conexion: {type(error).__name__}. ¿Esta el servicio en marcha?"
            resultados.append((caso, ok, estado))
            print(f"{'PASA ' if ok else 'FALLA'}  {caso['id']}  esperado {caso['estado']}, recibido {estado}  {caso['descripcion']}")
            if not ok:
                print(f"       cuerpo: {cuerpo[:200]}")
    return resultados


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    resultados = ejecutar_todos(args.url)
    fallas = sum(1 for _, ok, _ in resultados if not ok)
    print(f"\n{len(resultados) - fallas}/{len(resultados)} casos pasan contra {args.url}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
