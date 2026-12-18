"""Matriz de pruebas de FLOTAPP: escenarios validos, invalidos y de borde enlazados a la ficha (docs/ficha.md).

Escrita ANTES de ejecutar: cada "esperado" se defiende con la ficha o con el contrato de la API, nunca
con "es lo que hace mi servicio". No repite los casos de casos.py.

Campos: id, tipo (valido | invalido | borde), tecnica (para bordes), escenario, cubre (RF/CA),
peticion {metodo, ruta, json | archivo | pdf, rol}, antes (peticiones previas opcionales) y esperado {estado, contiene}.
"pdf" genera un PDF de demostracion al vuelo; "{hoy}" / "{hoy+30}" se reemplazan por fechas relativas a hoy.
En una ruta, "{borrador}" y "{aprobacion}" son los ids que entrego la peticion anterior. rol: dueno por omision.
"""

PERMISO_EFGH34 = {"metodo": "POST", "ruta": "/documentos", "archivo": "tests/pdfs_demo/permiso_efgh34.pdf"}


def confirmar(**correcciones):
    return {"metodo": "POST", "ruta": "/borradores/{borrador}/confirmar", "json": correcciones}



MATRIZ = [
    {"id": "MP-01", "tipo": "valido", "tecnica": None, "cubre": ["RF-03", "CA-08"],
     "escenario": "Pregunta en MAYUSCULAS y con espacios sobrantes: se responde igual, citando la fuente",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "   ¿DESDE CUÁNDO RIGE EL SOAP ANUAL?   "}},
     "esperado": {"estado": 200, "contiene": "soap.md"}},
    {"id": "MP-02", "tipo": "valido", "tecnica": None, "cubre": ["RF-01", "CA-01", "RF-05", "CA-16"],
     "escenario": "PDF nuevo de otra patente, leido y confirmado sin cambios, queda registrado con su vencimiento",
     "antes": [PERMISO_EFGH34],
     "peticion": confirmar(),
     "esperado": {"estado": 201, "contiene": "\"estado_registro\": \"registrado\""}},
    {"id": "MP-03", "tipo": "valido", "tecnica": None, "cubre": ["RF-04", "CA-03"],
     "escenario": "Tras confirmar un PDF que cambia la fecha del SOAP, la fecha registrada sigue siendo la anterior",
     "antes": [{"metodo": "POST", "ruta": "/documentos", "archivo": "tests/pdfs_demo/soap_abcd12_nueva_fecha.pdf"},
               confirmar()],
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
                "pdf": {"nombre": "soap_hoyy11.pdf", "lineas": ["PATENTE: HOYY11 TIPO: SOAP VENCE: {hoy}"]}},
               confirmar()],
     "peticion": {"metodo": "GET", "ruta": "/documentos/HOYY11"},
     "esperado": {"estado": 200, "contiene": "POR VENCER"}},
    {"id": "MP-10", "tipo": "borde", "tecnica": "fuera de alcance", "cubre": ["RF-03", "CA-09"],
     "escenario": "Pregunta en ingles: el corpus esta en espanol; lo esperado es el rechazo honesto, sin inventar",
     "peticion": {"metodo": "POST", "ruta": "/consultas", "json": {"pregunta": "When does the vehicle insurance expire?"}},
     "esperado": {"estado": 200, "contiene": "No tengo información suficiente"}},
    {"id": "MP-11", "tipo": "valido", "tecnica": None, "cubre": ["RF-05", "CA-18"],
     "escenario": "La persona corrige la fecha leida antes de guardar: se registra la fecha corregida",
     "antes": [{"metodo": "POST", "ruta": "/documentos",
                "pdf": {"nombre": "permiso_corr11.pdf", "lineas": ["PATENTE: CORR11 TIPO: Permiso de circulacion VENCE: 2099-03-31"]}}],
     "peticion": confirmar(vencimiento="2099-03-30"),
     "esperado": {"estado": 201, "contiene": "2099-03-30"}},
    {"id": "MP-12", "tipo": "borde", "tecnica": "regla de dominio", "cubre": ["RF-08", "CA-20"],
     "escenario": "Revision tecnica de ABCD12 (termina en 2) que dice julio: la norma dice mayo, debe advertir",
     "peticion": {"metodo": "POST", "ruta": "/documentos",
                  "pdf": {"nombre": "rt_abcd12.pdf", "lineas": ["PATENTE: ABCD12 TIPO: Revision tecnica VENCE: 2099-07-31"]}},
     "esperado": {"estado": 202, "contiene": "ultimo dia de mayo"}},
    {"id": "MP-13", "tipo": "borde", "tecnica": "limite exacto", "cubre": ["RF-06", "CA-17"],
     "escenario": "Documento que vence en exactamente 30 dias: es el primer umbral, debe haber aviso",
     "antes": [{"metodo": "POST", "ruta": "/documentos",
                "pdf": {"nombre": "soap_trei30.pdf", "lineas": ["PATENTE: TREI30 TIPO: SOAP VENCE: {hoy+30}"]}},
               confirmar()],
     "peticion": {"metodo": "GET", "ruta": "/recordatorios/pendientes"},
     "esperado": {"estado": 200, "contiene": "SOAP de TREI30 vence en 30 dias"}},
    {"id": "MP-14", "tipo": "invalido", "tecnica": None, "cubre": ["RF-11", "CA-25"],
     "escenario": "Un encargado intenta crearse una cuenta de dueno",
     "peticion": {"metodo": "POST", "ruta": "/usuarios", "rol": "encargado",
                  "json": {"usuario": "atajo", "clave": "una-clave-larga", "rol": "dueno"}},
     "esperado": {"estado": 403, "contiene": "sin_permiso"}},
    {"id": "MP-15", "tipo": "valido", "tecnica": None, "cubre": ["RF-07", "CA-19"],
     "escenario": "Calendario de una sola patente (en minusculas) incluye su SOAP vigente",
     "peticion": {"metodo": "GET", "ruta": "/calendario.ics?patente=abcd12"},
     "esperado": {"estado": 200, "contiene": "SUMMARY:Vence SOAP"}},
    {"id": "MP-16", "tipo": "borde", "tecnica": "representacion", "cubre": ["RF-09", "CA-22"],
     "escenario": "El mismo dato en otra forma: una foto PNG del certificado en vez de un PDF",
     "peticion": {"metodo": "POST", "ruta": "/documentos", "archivo": "tests/pdfs_demo/foto_revision_efgh34.png"},
     "esperado": {"estado": 202, "contiene": "EFGH34"}},
    {"id": "MP-17", "tipo": "borde", "tecnica": "limite exacto", "cubre": ["RF-10", "CA-27"],
     "escenario": "Mantencion a la que le faltan exactamente 1.000 km: el umbral cuenta, debe salir POR VENCER",
     "peticion": {"metodo": "PUT", "ruta": "/vehiculos/ABCD12/mantencion",
                  "json": {"km_actual": 59000, "ultima_km": 50000, "cada_km": 10000}},
     "esperado": {"estado": 200, "contiene": "POR VENCER"}},
]

# Explicacion de cada falla observada al ejecutar (causa: defecto | expectativa | limitacion | entorno).
# Un escenario que falla SIN entrada aqui hace fallar al ejecutor: ninguna falla queda sin explicar.
HALLAZGOS = {}
