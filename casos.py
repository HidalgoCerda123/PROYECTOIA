"""Tabla de casos de la API de FLOTAPP (requerimientos y CA en docs/ficha.md).

La usan tests/test_api.py (desde dentro, TestClient), cliente_externo.py (desde fuera, HTTP real),
registrar_pruebas.py y verificar_stack.py. El servicio debe correr con los datos de demostracion
(FLOTAPP_DATOS=<copia de tests/datos_demo.json>) y con un dueno inicial (FLOTAPP_ADMIN_USUARIO/CLAVE).
Ningun caso modifica los documentos registrados: subir deja un BORRADOR (202) sin registrar nada.
Se pueden repetir contra el mismo servidor (el mismo archivo devuelve el mismo borrador).

Cada caso: id, descripcion, metodo, ruta, estado, contiene y opcionalmente json (cuerpo), contenido
(cuerpo crudo, para JSON roto), archivo (PDF/PNG a subir, ruta relativa a la raiz del repo) y rol:
"dueno" (por omision), "encargado", "invalido" (token inventado) o None (sin sesion).
"""
import json
import os
import secrets

RAIZ = os.path.dirname(os.path.abspath(__file__))
PDFS = "tests/pdfs_demo"

CASOS = [
    # ---- validos
    {"id": "V-01", "descripcion": "Servicio vivo e informa el modelo activo",
     "metodo": "GET", "ruta": "/salud", "estado": 200, "contiene": "modelo_activo"},
    {"id": "V-02", "descripcion": "CA-08: pregunta dentro del corpus, responde citando soap.md",
     "metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "¿Desde cuándo rige el SOAP anual?"},
     "estado": 200, "contiene": "soap.md"},
    {"id": "V-03", "descripcion": "CA-09: pregunta fuera del corpus, rechazo explicito sin inventar fuentes",
     "metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "¿Cuál es la capital de Francia?"},
     "estado": 200, "contiene": "No tengo información suficiente y verificada"},
    {"id": "V-04", "descripcion": "CA-05: documentos de ABCD12, el permiso aparece VENCIDO",
     "metodo": "GET", "ruta": "/documentos/ABCD12", "estado": 200, "contiene": "VENCIDO"},
    {"id": "V-05", "descripcion": "RF-02: resumen de toda la flota con totales por estado",
     "metodo": "GET", "ruta": "/resumen", "estado": 200, "contiene": "totales"},
    {"id": "V-06", "descripcion": "CA-02: el mismo PDF ya registrado no se vuelve a leer",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/soap_abcd12.pdf",
     "estado": 200, "contiene": "ya_registrado"},
    {"id": "V-07", "descripcion": "CA-16: un PDF leido queda como borrador pendiente, sin registrarse",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/permiso_efgh34.pdf",
     "estado": 202, "contiene": "pendiente_confirmacion"},
    {"id": "V-08", "descripcion": "CA-22: una foto PNG del documento tambien se lee",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/foto_revision_efgh34.png",
     "estado": 202, "contiene": "Revision tecnica"},
    {"id": "V-09", "descripcion": "CA-23: una licencia de conducir se lee con su titular, sin patente",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/licencia_juan_perez.pdf",
     "estado": 202, "contiene": "Juan Perez"},
    {"id": "V-10", "descripcion": "CA-19: calendario .ics con los vencimientos futuros",
     "metodo": "GET", "ruta": "/calendario.ics", "estado": 200, "contiene": "BEGIN:VCALENDAR"},
    {"id": "V-11", "descripcion": "CA-20: fechas legales sugeridas para una patente (termina en 2 -> mayo)",
     "metodo": "GET", "ruta": "/vehiculos/ABCD12/sugerencias", "estado": 200, "contiene": "ultimo dia de mayo"},
    {"id": "V-12", "descripcion": "CA-17: recordatorios pendientes incluyen el permiso vencido",
     "metodo": "GET", "ruta": "/recordatorios/pendientes", "estado": 200, "contiene": "VENCIDO: Permiso de circulacion"},
    {"id": "V-13", "descripcion": "CA-18: tasa de acierto del modelo al leer",
     "metodo": "GET", "ruta": "/metricas/lectura", "estado": 200, "contiene": "tasa_acierto"},
    {"id": "V-14", "descripcion": "CA-24: la sesion dice el usuario y su rol",
     "metodo": "GET", "ruta": "/sesiones/actual", "estado": 200, "contiene": "dueno"},
    {"id": "V-15", "descripcion": "CA-25: el encargado puede consultar el resumen",
     "metodo": "GET", "ruta": "/resumen", "rol": "encargado", "estado": 200, "contiene": "ABCD12"},
    # ---- invalidos
    {"id": "I-01", "descripcion": "CA-10: faltan campos, cuerpo vacio {}",
     "metodo": "POST", "ruta": "/consultas", "json": {}, "estado": 422, "contiene": "pregunta"},
    {"id": "I-02", "descripcion": "CA-10: pregunta solo con espacios",
     "metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "     "}, "estado": 422, "contiene": "pregunta"},
    {"id": "I-03", "descripcion": "CA-10: pregunta de 600 caracteres (maximo 500)",
     "metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "a" * 600}, "estado": 422, "contiene": "500"},
    {"id": "I-04", "descripcion": "Tipo equivocado: pregunta numerica en vez de texto",
     "metodo": "POST", "ruta": "/consultas", "json": {"pregunta": 123}, "estado": 422, "contiene": "pregunta"},
    {"id": "I-05", "descripcion": "JSON cortado a la mitad",
     "metodo": "POST", "ruta": "/consultas", "contenido": '{"pregunta": "¿Cuándo vence el SOA',
     "estado": 422, "contiene": "entrada_invalida"},
    {"id": "I-06", "descripcion": "CA-07: patente mal formada, GET /documentos/ABC",
     "metodo": "GET", "ruta": "/documentos/ABC", "estado": 422, "contiene": "patente"},
    {"id": "I-07", "descripcion": "CA-06: patente con formato valido pero sin documentos",
     "metodo": "GET", "ruta": "/documentos/ZZZZ99", "estado": 404, "contiene": "no_encontrado"},
    {"id": "I-08", "descripcion": "Metodo no permitido: GET sobre /consultas (solo acepta POST)",
     "metodo": "GET", "ruta": "/consultas", "estado": 405, "contiene": "metodo_no_permitido"},
    {"id": "I-09", "descripcion": "Ruta inexistente",
     "metodo": "GET", "ruta": "/vehiculos", "estado": 404, "contiene": "no_encontrado"},
    {"id": "I-10", "descripcion": "CA-04: archivo con extension .pdf que no es un PDF",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/no_es_pdf.pdf",
     "estado": 422, "contiene": "archivo_invalido"},
    {"id": "I-11", "descripcion": "CA-04: PDF sin patente, tipo ni vencimiento",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/ilegible.pdf",
     "estado": 422, "contiene": "documento_ilegible"},
    {"id": "I-12", "descripcion": "Falta el archivo en POST /documentos",
     "metodo": "POST", "ruta": "/documentos", "estado": 422, "contiene": "archivo"},
    {"id": "I-13", "descripcion": "CA-16: confirmar un borrador que no existe",
     "metodo": "POST", "ruta": "/borradores/000000000000/confirmar", "json": {},
     "estado": 404, "contiene": "no_encontrado"},
    {"id": "I-14", "descripcion": "CA-12: decidir sobre una aprobacion inexistente",
     "metodo": "POST", "ruta": "/aprobaciones/000000000000", "json": {"aprobar": True},
     "estado": 404, "contiene": "no_encontrado"},
    {"id": "I-15", "descripcion": "Decision con tipo equivocado: aprobar=\"si\" en vez de true/false",
     "metodo": "POST", "ruta": "/aprobaciones/000000000000", "json": {"aprobar": "si"},
     "estado": 422, "contiene": "aprobar"},
    {"id": "I-16", "descripcion": "CA-24: sin sesion no se ve la flota",
     "metodo": "GET", "ruta": "/resumen", "rol": None, "estado": 401, "contiene": "no_autenticado"},
    {"id": "I-17", "descripcion": "CA-24: token inventado",
     "metodo": "GET", "ruta": "/resumen", "rol": "invalido", "estado": 401, "contiene": "no_autenticado"},
    {"id": "I-18", "descripcion": "CA-24: clave incorrecta al iniciar sesion",
     "metodo": "POST", "ruta": "/sesiones", "rol": None, "json": {"usuario": "nadie", "clave": "no-es-la-clave"},
     "estado": 401, "contiene": "incorrectos"},
    {"id": "I-19", "descripcion": "CA-25: el encargado no puede aprobar cambios de fecha",
     "metodo": "POST", "ruta": "/aprobaciones/000000000000", "rol": "encargado", "json": {"aprobar": True},
     "estado": 403, "contiene": "sin_permiso"},
    {"id": "I-20", "descripcion": "CA-25: el encargado no ve el historial",
     "metodo": "GET", "ruta": "/historial", "rol": "encargado", "estado": 403, "contiene": "sin_permiso"},
    {"id": "I-21", "descripcion": "CA-27: mantencion con intervalo absurdo (cada 10 km)",
     "metodo": "PUT", "ruta": "/vehiculos/ABCD12/mantencion",
     "json": {"km_actual": 1000, "ultima_km": 0, "cada_km": 10}, "estado": 422, "contiene": "cada_km"},
    {"id": "I-22", "descripcion": "CA-27: la ultima mantencion no puede tener mas km que el odometro",
     "metodo": "PUT", "ruta": "/vehiculos/ABCD12/mantencion",
     "json": {"km_actual": 1000, "ultima_km": 5000, "cada_km": 10000}, "estado": 422, "contiene": "ultima_km"},
    {"id": "I-23", "descripcion": "CA-24: crear usuario con clave corta",
     "metodo": "POST", "ruta": "/usuarios", "json": {"usuario": "corta", "clave": "123", "rol": "encargado"},
     "estado": 422, "contiene": "clave"},
    {"id": "I-24", "descripcion": "CA-21: descargar el original de un documento que no se subio",
     "metodo": "GET", "ruta": "/documentos/ABCD12/archivo?tipo=Seguro%20automotriz", "estado": 404, "contiene": "no_encontrado"},
    {"id": "I-25", "descripcion": "CA-18: confirmar con una fecha imposible (30 de febrero)",
     "metodo": "POST", "ruta": "/borradores/000000000000/confirmar", "json": {"vencimiento": "2099-02-30"},
     "estado": 422, "contiene": "vencimiento"},
]


def abrir_sesiones(cliente, usuario=None, clave=None):
    """Inicia sesion como dueno (FLOTAPP_ADMIN_USUARIO/CLAVE) y crea un encargado de prueba con clave aleatoria.
    Devuelve {"dueno": cabeceras, "encargado": cabeceras, "invalido": cabeceras, None: {}}."""
    usuario = usuario or os.getenv("FLOTAPP_ADMIN_USUARIO") or "admin"
    clave = clave or os.getenv("FLOTAPP_ADMIN_CLAVE")
    if not clave:
        raise RuntimeError("Falta FLOTAPP_ADMIN_CLAVE (la del dueno del servicio que se prueba).")
    r = cliente.post("/sesiones", json={"usuario": usuario, "clave": clave})
    if r.status_code != 200:
        raise RuntimeError(f"No se pudo iniciar sesion como {usuario}: {r.status_code}")
    dueno = {"Authorization": f"Bearer {r.json()['token']}"}
    encargado, clave_enc = f"enc_{secrets.token_hex(4)}", secrets.token_urlsafe(16)
    cliente.post("/usuarios", json={"usuario": encargado, "clave": clave_enc, "rol": "encargado"}, headers=dueno)
    r = cliente.post("/sesiones", json={"usuario": encargado, "clave": clave_enc})
    return {"dueno": dueno, "encargado": {"Authorization": f"Bearer {r.json()['token']}"},
            "invalido": {"Authorization": "Bearer token-inventado"}, None: {}}


def ejecutar_caso(cliente, caso, sesiones):
    """Ejecuta un caso con un cliente httpx2/TestClient. Devuelve (ok, estado, cuerpo).
    ok exige: estado esperado, texto esperado y, si es un error, el formato comun {codigo, mensaje[, datos]}."""
    peticion = {}
    if "json" in caso:
        peticion = {"json": caso["json"]}
    elif "contenido" in caso:
        peticion = {"content": caso["contenido"].encode("utf-8"), "headers": {"content-type": "application/json"}}
    elif "archivo" in caso:
        tipo = "image/png" if caso["archivo"].endswith(".png") else "application/pdf"
        with open(os.path.join(RAIZ, caso["archivo"]), "rb") as f:
            peticion = {"files": {"archivo": (os.path.basename(caso["archivo"]), f.read(), tipo)}}
    cabeceras = {**peticion.pop("headers", {}), **sesiones[caso.get("rol", "dueno")]}
    respuesta = cliente.request(caso["metodo"], caso["ruta"], headers=cabeceras, **peticion)
    cuerpo = respuesta.text
    try:
        visible = json.dumps(respuesta.json(), ensure_ascii=False)  # sin escapes ó, como lo lee una persona
    except ValueError:
        visible = cuerpo
    ok = respuesta.status_code == caso["estado"] and caso["contiene"] in visible
    if respuesta.status_code >= 400:
        try:
            claves = set(respuesta.json())
            ok = ok and {"codigo", "mensaje"} <= claves <= {"codigo", "mensaje", "datos"}
        except ValueError:
            ok = False
    return ok, respuesta.status_code, visible
