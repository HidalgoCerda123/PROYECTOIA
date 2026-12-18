"""Tabla de casos de la API de FLOTAPP (requerimientos y CA en docs/ficha.md).

La usan tests/test_api.py (desde dentro, TestClient), cliente_externo.py (desde fuera, HTTP real) y
registrar_pruebas.py. El servicio debe correr en modo simulado y con los datos de demostracion:
    FLOTAPP_MODO=simulado  FLOTAPP_DATOS=<copia de tests/datos_demo.json>
Ningun caso modifica los datos registrados (el 409 deja la aprobacion pendiente y no aplica nada).

Cada caso: id, descripcion, metodo, ruta, estado, contiene y opcionalmente json (cuerpo), contenido
(cuerpo crudo, para JSON roto) o archivo (PDF a subir, ruta relativa a la raiz del repo).
"""
import json
import os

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
    {"id": "I-13", "descripcion": "CA-03: PDF que cambia una fecha registrada queda en pausa sin aplicar",
     "metodo": "POST", "ruta": "/documentos", "archivo": f"{PDFS}/soap_abcd12_nueva_fecha.pdf",
     "estado": 409, "contiene": "requiere_aprobacion"},
    {"id": "I-14", "descripcion": "CA-12: decidir sobre una aprobacion inexistente",
     "metodo": "POST", "ruta": "/aprobaciones/000000000000", "json": {"aprobar": True},
     "estado": 404, "contiene": "no_encontrado"},
    {"id": "I-15", "descripcion": "Decision con tipo equivocado: aprobar=\"si\" en vez de true/false",
     "metodo": "POST", "ruta": "/aprobaciones/000000000000", "json": {"aprobar": "si"},
     "estado": 422, "contiene": "aprobar"},
]


def ejecutar_caso(cliente, caso):
    """Ejecuta un caso con un cliente httpx2/TestClient. Devuelve (ok, estado, cuerpo).
    ok exige: estado esperado, texto esperado y, si es un error, el formato comun {codigo, mensaje[, datos]}."""
    peticion = {}
    if "json" in caso:
        peticion = {"json": caso["json"]}
    elif "contenido" in caso:
        peticion = {"content": caso["contenido"].encode("utf-8"), "headers": {"content-type": "application/json"}}
    elif "archivo" in caso:
        with open(os.path.join(RAIZ, caso["archivo"]), "rb") as f:
            peticion = {"files": {"archivo": (os.path.basename(caso["archivo"]), f.read(), "application/pdf")}}
    respuesta = cliente.request(caso["metodo"], caso["ruta"], **peticion)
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
