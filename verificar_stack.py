"""Levanta FLOTAPP con Docker Compose en un proyecto aparte y la verifica de punta a punta.

  python verificar_stack.py [--api-port 8100] [--ui-port 8180] [--dejar-arriba]

Usa el proyecto "flotapp-verificacion" con su propio volumen: no toca tus datos ni otro compose en marcha.
Arranca SIN llave de Gemini y en modo simulado, con una clave de dueno ALEATORIA generada en cada corrida.
Comprobaciones:
  STACK-1 la API responde /salud           STACK-2 la interfaz responde, reenvia a la API y exige sesion
  STACK-3 los contenedores no corren como root   STACK-4 la imagen no lleva secretos ni .env
  STACK-5 la tabla de casos (casos.py) pasa completa contra el contenedor
  STACK-6 los datos sobreviven a reiniciar la API (volumen); la sesion no (vuelve a pedir login)
  STACK-7 el servicio de recordatorios corre y deja avisos en la bandeja del volumen compartido
Sale con codigo 0 solo si se cumplen las 7. Al terminar baja todo y borra el volumen (salvo --dejar-arriba).
"""
import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import time

import httpx2

from casos import CASOS, abrir_sesiones, ejecutar_caso

RAIZ = os.path.dirname(os.path.abspath(__file__))
PROYECTO = "flotapp-verificacion"
PDFS = os.path.join(RAIZ, "tests", "pdfs_demo")
BASE_ABCD12 = ["soap_abcd12.pdf", "permiso_abcd12.pdf", "padron_abcd12.pdf"]  # = tests/datos_demo.json


ENTORNO = dict(os.environ)  # main() fija puertos, modo y llave vacia; TODA llamada a compose usa este entorno


def compose(*args, capturar=True):
    return subprocess.run(["docker", "compose", "-p", PROYECTO, *args], cwd=RAIZ, env=ENTORNO,
                          capture_output=capturar, text=True, encoding="utf-8", errors="replace")


def sembrar_por_api(cliente, cabeceras):
    """Crea el estado de demostracion subiendo y confirmando PDF por la API (el mismo camino que un usuario)."""
    for nombre in BASE_ABCD12:
        with open(os.path.join(PDFS, nombre), "rb") as f:
            r = cliente.post("/documentos", files={"archivo": (nombre, f.read(), "application/pdf")}, headers=cabeceras)
        if r.status_code == 202:
            r = cliente.post(f"/borradores/{r.json()['borrador_id']}/confirmar", json={}, headers=cabeceras)
        if r.status_code not in (200, 201):
            return False, f"{nombre} -> {r.status_code}"
    return True, "3 PDF de ABCD12 subidos y confirmados"


def comprobar(api_url, ui_url):
    resultados = []
    with httpx2.Client(base_url=api_url, timeout=60) as api, httpx2.Client(base_url=ui_url, timeout=60) as ui:
        r = api.get("/salud")
        resultados.append(("STACK-1 la API responde", r.status_code == 200 and r.json().get("modelo_activo") == "simulado",
                           f"{r.status_code} {r.text[:80]}"))

        r1, r2, r3, r4 = ui.get("/salud"), ui.get("/api/salud"), ui.get("/"), ui.get("/api/resumen")
        ok = r1.status_code == 200 and r2.status_code == 200 and "FLOTAPP" in r3.text and r4.status_code == 401
        resultados.append(("STACK-2 la interfaz responde, reenvia a la API y exige sesion", ok,
                           f"/salud {r1.status_code}, /api/salud {r2.status_code}, / {r3.status_code}, "
                           f"/api/resumen sin sesion {r4.status_code}"))

        uids = {s: compose("exec", "-T", s, "id", "-u").stdout.strip() for s in ("api", "interfaz", "recordatorios")}
        resultados.append(("STACK-3 sin root en los contenedores", all(u and u != "0" for u in uids.values()),
                           ", ".join(f"{s} uid={u or '?'}" for s, u in uids.items())))

        problemas = []
        for imagen in ("flotapp/api:0.4", "flotapp/interfaz:0.2"):
            info = subprocess.run(["docker", "image", "inspect", imagen, "--format", "{{json .Config.Env}}"],
                                  capture_output=True, text=True)
            variables = json.loads(info.stdout or "[]")
            problemas += [v.split("=")[0] for v in variables if re.search(r"KEY|TOKEN|SECRET|PASSWORD", v.split("=")[0], re.I)]
        if compose("exec", "-T", "api", "test", "-e", "/app/.env").returncode == 0:
            problemas.append("/app/.env dentro de la imagen")
        resultados.append(("STACK-4 sin secretos en las imagenes", not problemas, ", ".join(problemas) or "ninguno"))

        sesiones = abrir_sesiones(api, "admin", ENTORNO["FLOTAPP_ADMIN_CLAVE"])
        ok_semilla, detalle = sembrar_por_api(api, sesiones["dueno"])
        fallas = [c["id"] for c in CASOS if not ejecutar_caso(api, c, sesiones)[0]] if ok_semilla else ["sin datos base"]
        resultados.append(("STACK-5 tabla de casos contra el contenedor", ok_semilla and not fallas,
                           f"{detalle}; {len(CASOS) - len(fallas)}/{len(CASOS)} casos" + (f" (fallan {fallas})" if fallas else "")))

    compose("restart", "api")
    estado, sesion_vieja = "sin respuesta", "?"
    with httpx2.Client(base_url=api_url, timeout=10) as api:
        for _ in range(60):  # espera a que la API vuelva (hasta ~60 s)
            try:
                sesion_vieja = api.get("/resumen", headers=sesiones["dueno"]).status_code
                nuevas = abrir_sesiones(api, "admin", ENTORNO["FLOTAPP_ADMIN_CLAVE"])
                estado = api.get("/documentos/ABCD12", headers=nuevas["dueno"]).status_code
                break
            except (httpx2.HTTPError, RuntimeError):
                time.sleep(1)
    resultados.append(("STACK-6 los datos persisten al reiniciar; la sesion no", estado == 200 and sesion_vieja == 401,
                       f"token anterior -> {sesion_vieja}; GET /documentos/ABCD12 con login nuevo -> {estado}"))

    # el proceso programado comparte el volumen: se ejecuta una vez a mano y se lee la bandeja por la API
    corrida = compose("exec", "-T", "recordatorios", "python", "-m", "servicio.recordatorios")
    with httpx2.Client(base_url=api_url, timeout=10) as api:
        bandeja = api.get("/recordatorios/bandeja", headers=nuevas["dueno"]).json() if estado == 200 else []
    vencido = any("Permiso de circulacion" in a for b in bandeja for a in b["avisos"])
    resultados.append(("STACK-7 recordatorios programados escriben en el volumen compartido",
                       corrida.returncode == 0 and vencido,
                       f"{(corrida.stdout or corrida.stderr).strip()[-80:]}; bandeja con el permiso vencido: {vencido}"))
    return resultados


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-port", default="8100")
    parser.add_argument("--ui-port", default="8180")
    parser.add_argument("--dejar-arriba", action="store_true")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    if subprocess.run(["docker", "ps"], capture_output=True).returncode != 0:
        print("Docker no responde: abre Docker Desktop y vuelve a intentar (docker ps debe funcionar).")
        return 1
    ENTORNO.update(API_PORT=args.api_port, UI_PORT=args.ui_port, FLOTAPP_MODO="simulado", GEMINI_API_KEY="",
                   FLOTAPP_ADMIN_USUARIO="admin", FLOTAPP_ADMIN_CLAVE=secrets.token_urlsafe(18),
                   SMTP_HOST="", AVISOS_CORREO_PARA="", RECORDATORIOS_CADA_HORAS="24")
    inicio = time.perf_counter()
    arriba = compose("up", "-d", "--build", "--wait", "--wait-timeout", "240")
    if arriba.returncode != 0:
        print("No se pudo levantar la composicion:\n" + arriba.stderr[-1500:])
        compose("down", "-v")
        return 1
    print(f"Composicion arriba en {time.perf_counter() - inicio:.0f} s (API :{args.api_port}, interfaz :{args.ui_port})")
    try:
        resultados = comprobar(f"http://127.0.0.1:{args.api_port}", f"http://127.0.0.1:{args.ui_port}")
    finally:
        if not args.dejar_arriba:
            compose("down", "-v")
    for nombre, ok, detalle in resultados:
        print(f"{'OK   ' if ok else 'FALLA'} {nombre}: {detalle}")
    cumplidas = sum(ok for _, ok, _ in resultados)
    print(f"{cumplidas} de {len(resultados)} comprobaciones del stack cumplidas")
    return 0 if cumplidas == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
