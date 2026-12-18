"""Matriz de pruebas de FLOTAPP: escenarios validos, invalidos y de borde enlazados a la ficha (docs/ficha.md).

Escrita ANTES de ejecutar: cada "esperado" se defiende con la ficha o con el contrato de la API, nunca
con "es lo que hace mi servicio". No repite los casos de casos.py.

Campos: id, tipo (valido | invalido | borde), tecnica (para bordes), escenario, cubre (RF/CA),
peticion {metodo, ruta, json | archivo | pdf}, antes (peticiones previas opcionales) y esperado {estado, contiene}.
"pdf" genera un PDF de demostracion al vuelo; "{hoy}" se reemplaza por la fecha del dia.
"""

MATRIZ = [
    {"id": "MP-01", "tipo": "valido", "tecnica": None, "cubre": ["RF-03", "CA-08"],
     "escenario": "Pregunta en MAYUSCULAS y con espacios sobrantes: se responde igual, citando la fuente",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "   ¿DESDE CUÁNDO RIGE EL SOAP ANUAL?   "}},
     "esperado": {"estado": 200, "contiene": "soap.md"}},
    {"id": "MP-02", "tipo": "valido", "tecnica": None, "cubre": ["RF-01", "CA-01"],
     "escenario": "PDF nuevo de otra patente queda registrado con su vencimiento",
     "peticion": {"metodo": "POST", "ruta": "/documentos", "archivo": "tests/pdfs_demo/permiso_efgh34.pdf"},
     "esperado": {"estado": 201, "contiene": "\"estado_registro\": \"registrado\""}},
    {"id": "MP-03", "tipo": "valido", "tecnica": None, "cubre": ["RF-04", "CA-03"],
     "escenario": "Tras subir un PDF que cambia la fecha del SOAP, la fecha registrada sigue siendo la anterior",
     "antes": [{"metodo": "POST", "ruta": "/documentos", "archivo": "tests/pdfs_demo/soap_abcd12_nueva_fecha.pdf"}],
     "peticion": {"metodo": "GET", "ruta": "/documentos/ABCD12"},
     "esperado": {"estado": 200, "contiene": "2099-03-31"}},
    {"id": "MP-04", "tipo": "invalido", "tecnica": None, "cubre": ["RF-03", "CA-10"],
     "escenario": "Campo con nombre equivocado ('texto' en vez de 'pregunta')",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"texto": "¿Qué cubre el SOAP?"}},
     "esperado": {"estado": 422, "contiene": "pregunta"}},
    {"id": "MP-05", "tipo": "borde", "tecnica": "limite exacto", "cubre": ["RF-03", "CA-10"],
     "escenario": "Pregunta de exactamente 500 caracteres: es el maximo permitido, se acepta",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "¿Qué cubre el SOAP? " + "x" * 480}},
     "esperado": {"estado": 200, "contiene": "respuesta"}},
    {"id": "MP-06", "tipo": "borde", "tecnica": "limite y uno mas", "cubre": ["RF-03", "CA-10"],
     "escenario": "Pregunta de 501 caracteres: se rechaza y el mensaje dice el maximo",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "¿Qué cubre el SOAP? " + "x" * 481}},
     "esperado": {"estado": 422, "contiene": "500"}},
    {"id": "MP-07", "tipo": "borde", "tecnica": "representacion", "cubre": ["RF-02", "CA-05"],
     "escenario": "Patente registrada escrita en minusculas (abcd12): es la misma patente",
     "peticion": {"metodo": "GET", "ruta": "/documentos/abcd12"},
     "esperado": {"estado": 200, "contiene": "ABCD12"}},
    {"id": "MP-08", "tipo": "borde", "tecnica": "existe en forma pero no en datos", "cubre": ["RF-02", "CA-06"],
     "escenario": "Patente de formato antiguo valido (AB1234) sin documentos registrados",
     "peticion": {"metodo": "GET", "ruta": "/documentos/AB1234"},
     "esperado": {"estado": 404, "contiene": "no_encontrado"}},
    {"id": "MP-09", "tipo": "borde", "tecnica": "limite exacto", "cubre": ["RF-02", "CA-05"],
     "escenario": "Documento que vence HOY: la ficha dice que el aviso cuenta el mismo dia, debe salir POR VENCER",
     "antes": [{"metodo": "POST", "ruta": "/documentos",
                "pdf": {"nombre": "soap_hoyy11.pdf", "lineas": ["PATENTE: HOYY11 TIPO: SOAP VENCE: {hoy}"]}}],
     "peticion": {"metodo": "GET", "ruta": "/documentos/HOYY11"},
     "esperado": {"estado": 200, "contiene": "POR VENCER"}},
    {"id": "MP-10", "tipo": "borde", "tecnica": "fuera de alcance", "cubre": ["RF-03", "CA-09"],
     "escenario": "Pregunta en ingles: el corpus esta en espanol; lo esperado es el rechazo honesto, sin inventar",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "When does the vehicle insurance expire?"}},
     "esperado": {"estado": 200, "contiene": "No tengo información suficiente"}},
]

# Explicacion de cada falla observada al ejecutar (causa: defecto | expectativa | limitacion | entorno).
# Un escenario que falla SIN entrada aqui hace fallar al ejecutor: ninguna falla queda sin explicar.
HALLAZGOS = {}
