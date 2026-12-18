"""Prueba en frío: clona el repositorio y sigue el README como lo haría alguien nuevo (camino con Docker).

  python probar_en_frio.py                       # clona el commit actual de esta carpeta (lo no commiteado NO entra)
  python probar_en_frio.py --origen https://github.com/HidalgoCerda123/PROYECTOIA.git
  python probar_en_frio.py --api-port 8110 --ui-port 8190

Cinco pasos, los mismos del README:
  FRIO-1 Instalación: git clone y los archivos que el README nombra existen en el clon.
  FRIO-2 Configuración: copy .env.example .env, sin editarlo (como un revisor que no configura nada).
  FRIO-3 Cómo arrancar: docker compose up -d --build --wait (proyecto aparte "flotapp-frio", sin llave de Gemini).
  FRIO-4 Primer uso y cómo comprobar: crear la cuenta del dueño (clave aleatoria), /salud, subir
         soap_abcd12.pdf (202), confirmar (201) y verlo en /documentos/ABCD12.
  FRIO-5 La interfaz responde y su proxy llega a la API.
Al terminar baja el proyecto "flotapp-frio" con su volumen y borra el clon; no toca otros compose ni tus datos.
Sale con 0 solo si se cumplen los cinco.
"""
import argparse
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import time

import httpx2

RAIZ = os.path.dirname(os.path.abspath(__file__))
PROYECTO = "flotapp-frio"
NOMBRADOS_EN_README = ["requirements-dev.txt", "constraints.txt", ".env.example", "compose.yaml", "Dockerfile",
                       "interfaz/servidor.py", "servicio/main.py", "tests/pdfs_demo/soap_abcd12.pdf"]


def correr(args, cwd, entorno=None, timeout=900):
    p = subprocess.run(args, cwd=cwd, env=entorno, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]


def borrar(ruta):
    def forzar(funcion, camino, _):  # git deja archivos de solo lectura en .git
        os.chmod(camino, stat.S_IWRITE)
        funcion(camino)
    shutil.rmtree(ruta, onexc=forzar)


def probar(origen, api_port, ui_port):
    resultados = []
    carpeta = tempfile.mkdtemp(prefix="flotapp_frio_")
    clon = os.path.join(carpeta, "PROYECTOIA")
    clave = secrets.token_urlsafe(18)
    entorno = {**os.environ, "API_PORT": str(api_port), "UI_PORT": str(ui_port), "FLOTAPP_MODO": "simulado",
               "GEMINI_API_KEY": "", "FLOTAPP_ADMIN_CLAVE": "",
               "SMTP_HOST": "", "AVISOS_CORREO_PARA": ""}  # nunca la llave, la clave ni el correo de quien prueba
    levantado = False
    try:
        ok, salida = correr(["git", "clone", "--quiet", origen, clon], carpeta)
        faltan = [f for f in NOMBRADOS_EN_README if not os.path.exists(os.path.join(clon, f))] if ok else ["el clon"]
        resultados.append(("FRIO-1 git clone y archivos del README", ok and not faltan,
                           "faltan " + ", ".join(faltan) if faltan else "clonado; " + str(len(NOMBRADOS_EN_README)) + " archivos presentes"))
        if not resultados[-1][1]:
            return resultados

        shutil.copy(os.path.join(clon, ".env.example"), os.path.join(clon, ".env"))
        resultados.append(("FRIO-2 .env copiado de .env.example sin editar", True, "sin llave ni clave del dueño"))

        inicio = time.time()
        levantado = True
        ok, salida = correr(["docker", "compose", "-p", PROYECTO, "up", "-d", "--build", "--wait"], clon, entorno)
        resultados.append(("FRIO-3 docker compose up -d --build --wait", ok,
                           f"{time.time() - inicio:.0f} s" if ok else salida[0]))
        if not ok:
            return resultados

        api_url, ui_url = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{ui_port}"
        with httpx2.Client(base_url=api_url, timeout=60) as api:
            pasos = []
            salud = api.get("/salud")
            pasos.append(salud.status_code == 200 and salud.json() == {"estado": "ok", "modelo_activo": "simulado"})
            pendiente = api.get("/configuracion-inicial").json().get("pendiente") is True
            alta = api.post("/configuracion-inicial", json={"usuario": "revisor", "clave": clave})
            token = alta.json().get("token") if alta.status_code == 201 and pendiente else None
            cab = {"Authorization": f"Bearer {token}"}
            with open(os.path.join(clon, "tests", "pdfs_demo", "soap_abcd12.pdf"), "rb") as f:
                subida = api.post("/documentos", files={"archivo": ("soap_abcd12.pdf", f.read(), "application/pdf")},
                                  headers=cab)
            leido = subida.json() if subida.status_code == 202 else {}
            pasos.append(bool(token) and leido.get("patente") == "ABCD12" and leido.get("tipo") == "SOAP")
            confirmado = api.post(f"/borradores/{leido.get('borrador_id')}/confirmar", json={}, headers=cab)
            docs = api.get("/documentos/ABCD12", headers=cab)
            pasos.append(confirmado.status_code == 201 and docs.status_code == 200
                         and any(d["tipo"] == "SOAP" for d in docs.json()["documentos"]))
        resultados.append(("FRIO-4 primer uso (dueño), /salud, subir (202), confirmar (201) y consultar", all(pasos),
                           f"dueño {alta.status_code}, salud {salud.status_code}, subida {subida.status_code}, "
                           f"confirmar {confirmado.status_code}"))

        with httpx2.Client(base_url=ui_url, timeout=60) as ui:
            pagina = ui.get("/")
            proxy = ui.get("/api/salud")
        resultados.append(("FRIO-5 la interfaz responde y su proxy llega a la API",
                           pagina.status_code == 200 and "FLOTAPP" in pagina.text and proxy.status_code == 200,
                           f"página {pagina.status_code}, /api/salud {proxy.status_code}"))
        return resultados
    finally:
        if levantado:
            correr(["docker", "compose", "-p", PROYECTO, "down", "-v"], clon, entorno)
        borrar(carpeta)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--origen", default=RAIZ, help="repositorio a clonar (por omisión, esta carpeta)")
    parser.add_argument("--api-port", type=int, default=8110)
    parser.add_argument("--ui-port", type=int, default=8190)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    resultados = probar(args.origen, args.api_port, args.ui_port)
    for nombre, ok, detalle in resultados:
        print(f"{'OK   ' if ok else 'FALLA'} {nombre}: {detalle}")
    cumplen = sum(ok for _, ok, _ in resultados)
    print(f"Prueba en frío: {cumplen} de 5 pasos cumplidos")
    return 0 if cumplen == 5 else 1


if __name__ == "__main__":
    sys.exit(main())
