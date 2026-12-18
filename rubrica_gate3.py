"""Rubrica del Gate 3 (pesos del enunciado) y comprobaciones automaticas que la respaldan en FLOTAPP.

Es una AUTOEVALUACION DE EVIDENCIA: dice que parte de cada criterio tiene evidencia ejecutable que pasa. No
reemplaza la nota del profesor (la demo y la defensa se evalua en vivo).

Los no compensables reales estan en el rubrica_gate3.py del curso, que no tenemos: los de abajo son una
PROPUESTA nuestra y hay que contrastarlos con los oficiales antes de entregar.
"""

UMBRAL = 60          # aprueba con 60 de 100 (nota 4,0)
EXIGENCIA = 0.60

# id, nombre, peso, comprobaciones (nombres de verificar_gate3.COMPROBACIONES)
CRITERIOS = [
    ("C1", "Problema, requerimientos y arquitectura", 10, ["ficha", "arquitectura", "decisiones"]),
    ("C2", "Funcionamiento de punta a punta", 25, ["pruebas_api", "pruebas_funciones", "registro_casos", "matriz", "demo", "stack"]),
    ("C3", "Integración de IA, orquestación y RAG", 15, ["pruebas_rag", "pruebas_seguridad", "corrida_real"]),
    ("C4", "Backend FastAPI y Docker", 15, ["dockerfile_api", "dockerfile_interfaz", "compose", "stack"]),
    ("C5", "QA y pruebas", 10, ["pytest", "matriz", "registro_casos"]),
    ("C6", "Seguridad, riesgos y trazabilidad", 10, ["riesgos", "secretos", "pruebas_seguridad", "trazabilidad"]),
    ("C7", "Documentación técnica", 5, ["readme", "limitaciones", "frio"]),
    ("C8", "Demo y defensa", 10, ["demo", "respaldo", "defensa"]),
]

# Propuesta: si alguno falla, el Gate no se aprueba aunque el puntaje pase el umbral.
NO_COMPENSABLES = [
    ("NC-1", "La aplicación arranca con docker compose y /salud responde", ["stack"]),
    ("NC-2", "Ningún secreto en el repositorio ni en la imagen", ["secretos"]),
    ("NC-3", "Sin excepciones no capturadas: los errores salen con formato común y el 500 es genérico",
     ["nodo:tests/test_api.py::test_500_es_generico_y_no_filtra_detalles",
      "nodo:tests/test_gate2.py::test_1_pipeline_sin_excepciones"]),
    ("NC-4", "Las respuestas citan una fuente que existe", ["nodo:tests/test_gate2.py::test_2_respuesta_cita_fuente"]),
    ("NC-5", "Supervisión humana real antes de cambiar una fecha",
     ["nodo:tests/test_api.py::test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar",
      "nodo:tests/test_api.py::test_solo_el_dueno_decide_un_cambio_de_fecha",
      "nodo:tests/test_api.py::test_pdf_nuevo_queda_en_borrador_y_se_registra_al_confirmar"]),
    ("NC-6", "Logs sin el contenido de preguntas ni documentos",
     ["nodo:tests/test_gate2.py::test_3_logs_sin_contenido_crudo",
      "nodo:tests/test_api.py::test_cada_respuesta_trae_trace_id_y_el_log_no_guarda_la_pregunta",
      "nodo:tests/test_seguridad.py::test_A09_claves_y_tokens_nunca_quedan_en_claro",
      "nodo:tests/test_seguridad.py::test_A12_la_clave_del_correo_no_sale_en_logs_ni_errores"]),
    ("NC-7", "Los datos de la flota solo se ven con sesión y según el rol",
     ["nodo:tests/test_seguridad.py::test_A10_el_encargado_no_puede_crear_usuarios_ni_subirse_de_rol",
      "nodo:tests/test_seguridad.py::test_A11_cerrar_sesion_invalida_el_token",
      "nodo:tests/test_seguridad.py::test_A08_fuerza_bruta_bloquea_el_usuario"]),
]


def nota(puntaje):
    """Escala 1,0 a 7,0 con 60 % de exigencia."""
    corte = EXIGENCIA * 100
    if puntaje < corte:
        return round(1 + 3 * puntaje / corte, 1)
    return round(4 + 3 * (puntaje - corte) / (100 - corte), 1)
