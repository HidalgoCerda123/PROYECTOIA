"""Comprueba la cobertura de la tabla de casos, la ejecuta y escribe docs/registro_pruebas.md.

  python registrar_pruebas.py                                 # desde dentro (TestClient, simulado, copia de datos demo)
  python registrar_pruebas.py --url http://127.0.0.1:8000     # contra el servicio en marcha
                                                              # (con su FLOTAPP_ADMIN_CLAVE en el entorno)
Sale con codigo 0 solo si la cobertura es suficiente y todos los casos pasan.
"""
import argparse
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

RAIZ = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(RAIZ, "docs", "registro_pruebas.md")


def revisar_cobertura(casos):
    validos = [c for c in casos if c["id"].startswith("V-")]
    invalidos = [c for c in casos if c["id"].startswith("I-")]
    problemas = []
    if len(validos) < 3:
        problemas.append(f"faltan casos validos ({len(validos)}/3)")
    if len(invalidos) < 5:
        problemas.append(f"faltan casos invalidos ({len(invalidos)}/5)")
    for estado in (401, 403, 404, 405, 422):
        if estado not in {c["estado"] for c in invalidos}:
            problemas.append(f"ningun caso invalido espera {estado}")
    if len({c["id"] for c in casos}) != len(casos):
        problemas.append("hay ids repetidos")
    return problemas


def _commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "desconocido"


def _cliente(url):
    if url:
        import httpx2
        cliente = httpx2.Client(base_url=url, timeout=60)
        try:
            modelo = cliente.get("/salud").json().get("modelo_activo", "?")
        except (httpx2.HTTPError, ValueError):
            modelo = "?"
        return cliente, f"HTTP real en {url} (modelo {modelo})"
    temporal = tempfile.mkdtemp(prefix="flotapp_registro_")
    shutil.copy(os.path.join(RAIZ, "tests", "datos_demo.json"), os.path.join(temporal, "flotapp.json"))
    os.environ.update(FLOTAPP_MODO="simulado", FLOTAPP_DATOS=os.path.join(temporal, "flotapp.json"),
                      FLOTAPP_SUPERVISION=os.path.join(temporal, "supervision.sqlite"),
                      FLOTAPP_ADMIN_USUARIO="admin", FLOTAPP_ADMIN_CLAVE=secrets.token_urlsafe(16))
    from fastapi.testclient import TestClient
    from servicio.main import app
    return TestClient(app, raise_server_exceptions=False), "TestClient (modo simulado, copia de los datos de demostracion)"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    from casos import CASOS, abrir_sesiones, ejecutar_caso

    problemas = revisar_cobertura(CASOS)
    if problemas:
        print("Cobertura insuficiente: " + "; ".join(problemas))
        return 1

    cliente, servicio = _cliente(args.url)
    try:
        sesiones = abrir_sesiones(cliente)
    except Exception as error:
        print(f"No se pudo iniciar sesion: {error}")
        return 1
    filas, fallas = [], 0
    for caso in CASOS:
        try:
            ok, estado, _ = ejecutar_caso(cliente, caso, sesiones)
        except Exception as error:  # servicio caido o sin conexion
            print(f"No se pudo ejecutar {caso['id']}: {type(error).__name__}. ¿Esta el servicio en marcha?")
            return 1
        fallas += 0 if ok else 1
        rol = caso.get("rol", "dueno")
        peticion = (f"{caso['metodo']} {caso['ruta']}" + (f" ({os.path.basename(caso['archivo'])})" if "archivo" in caso else "")
                    + ("" if rol == "dueno" else f" [{rol or 'sin sesion'}]"))
        filas.append(f"| {caso['id']} | {caso['descripcion']} | `{peticion}` | {caso['estado']} | {estado} | "
                     f"{'PASA' if ok else 'FALLA'} |")

    resumen = "PASA" if not fallas else f"FALLA ({fallas} casos)"
    texto = "\n".join([
        "# Registro de pruebas de la API",
        "",
        "Generado por `python registrar_pruebas.py`; no se edita a mano. Casos en `casos.py`, criterios en `docs/ficha.md`.",
        "",
        f"- Fecha: {datetime.now().isoformat(timespec='minutes')}",
        f"- Commit: {_commit()}",
        f"- Servicio probado: {servicio}",
        f"- Resultado: **{resumen}** ({len(CASOS) - fallas}/{len(CASOS)} casos)",
        "",
        "| Caso | Descripción | Petición | Esperado | Recibido | Resultado |",
        "|---|---|---|---|---|---|",
        *filas,
        "",
    ])
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(texto)
    print(f"Registro escrito en docs/registro_pruebas.md: {resumen} ({len(CASOS) - fallas}/{len(CASOS)})")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
