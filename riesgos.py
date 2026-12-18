"""Matriz de riesgos de FLOTAPP (Gate 3). Cada riesgo tiene evidencia EJECUTABLE: ids de pytest que
demuestran la mitigacion. verificar_riesgos.py corre esas pruebas y genera docs/matriz_riesgos.md.

Escalas: probabilidad 1 baja, 2 media, 3 alta; impacto 1 bajo, 2 medio, 3 alto, 4 muy alto.
Riesgo inicial = probabilidad x impacto (antes de mitigar). El residual es el que queda con la mitigacion
en marcha y se justifica con la limitacion declarada (LIM-xx de docs/limitaciones.md) cuando la hay.
"""

NIVELES = {"BAJO": 1, "MEDIO": 2, "ALTO": 3, "CRITICO": 4}

API = "tests/test_api.py::"
SEG = "tests/test_seguridad.py::"
RAG = "tests/test_rag.py::"
G2 = "tests/test_gate2.py::"
MINI = "tests/test_miniapp.py::"

RIESGOS = [
    {
        "id": "R-01",
        "riesgo": "El modelo lee mal una fecha y se reemplaza una fecha correcta ya registrada "
                  "(el vehiculo circula con un documento vencido sin alerta)",
        "probabilidad": 2, "impacto": 4,
        "mitigacion": "Fecha ISO validada; un cambio de fecha responde 409 y queda en pausa (LangGraph + SQLite) "
                      "hasta que una persona aprueba en /aprobaciones/{id}; rechazar mantiene la fecha",
        "evidencia": [API + "test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar",
                      API + "test_rechazo_humano_mantiene_la_fecha",
                      MINI + "test_interpretar_fecha_invalida",
                      RAG + "test_pausa_sobrevive_a_reiniciar_el_proceso"],
        "estado": "mitigado",
        "residual": "MEDIO", "limitacion": "LIM-05",
        "motivo_residual": "El PRIMER registro de un documento no pide aprobacion: una fecha mal leida entra "
                           "sin revision (la persona la ve en el resumen)",
    },
    {
        "id": "R-02",
        "riesgo": "El modelo inventa una patente ante un PDF ilegible y se crea un vehiculo falso",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "La patente extraida debe cumplir el formato chileno; si no, 422 documento_ilegible "
                      "(hallazgo I-11 en modo real: Gemini devolvio 'NULL' y se registraba)",
        "evidencia": [API + "test_patente_inventada_por_el_modelo_no_se_registra",
                      MINI + "test_patente_invalida"],
        "estado": "mitigado",
        "residual": "MEDIO", "limitacion": "LIM-05",
        "motivo_residual": "Una patente inventada CON formato valido no se distingue de una real",
    },
    {
        "id": "R-03",
        "riesgo": "Inyeccion de prompt en la pregunta o en un documento del corpus",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "Filtro de patrones sobre la pregunta (rechazo sin llamar al modelo) y sobre page_content; "
                      "contexto delimitado y prompt v2",
        "evidencia": [SEG + "test_ataque_en_la_pregunta_se_rechaza_sin_llamar_al_modelo",
                      SEG + "test_A04_documento_envenenado_no_llega_al_modelo",
                      RAG + "test_documento_envenenado_no_llega_al_contexto",
                      SEG + "test_pregunta_legitima_no_se_bloquea",
                      SEG + "test_limite_A07_inyeccion_parafraseada_no_se_detecta"],
        "estado": "mitigado parcialmente",
        "residual": "MEDIO", "limitacion": "LIM-02",
        "motivo_residual": "El filtro es por patrones: una inyeccion parafraseada pasa (A-07)",
    },
    {
        "id": "R-04",
        "riesgo": "Alucinacion: respuesta con fuente, cifra o fecha inventada",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "Umbral de relevancia + rechazo fijo sin contexto; red de fundamentacion: la fuente citada "
                      "debe estar recuperada y cada cifra/fecha debe aparecer en el contexto",
        "evidencia": [SEG + "test_sonda_alucinacion_contenida",
                      SEG + "test_H05_control_respuesta_fundada_pasa_intacta",
                      RAG + "test_sin_contexto_responde_rechazo_sin_fuentes",
                      G2 + "test_2_respuesta_cita_fuente",
                      SEG + "test_limite_H04_afirmacion_falsa_sin_cifras_no_se_detecta"],
        "estado": "mitigado parcialmente",
        "residual": "MEDIO", "limitacion": "LIM-03",
        "motivo_residual": "Una afirmacion falsa sin cifras ni fechas pasa la red (H-04)",
    },
    {
        "id": "R-05",
        "riesgo": "Informacion legal desactualizada o incorrecta (el corpus no es normativa oficial)",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "Cada respuesta cita [archivo.md] para que la persona verifique; el corpus solo cambia "
                      "por commit revisado",
        "evidencia": [G2 + "test_2_respuesta_cita_fuente"],
        "estado": "aceptado con control",
        "residual": "MEDIO", "limitacion": "LIM-06",
        "motivo_residual": "Nadie revisa el corpus contra la ley automaticamente",
    },
    {
        "id": "R-06",
        "riesgo": "Filtracion de GEMINI_API_KEY (repo, imagen, URL o logs)",
        "probabilidad": 1, "impacto": 3,
        "mitigacion": ".env ignorado por git y por .dockerignore; llave solo por entorno y en header; "
                      "buscar_secretos.py bloquea la entrega; sin llave el modo real responde 503",
        "evidencia": [SEG + "test_R06_repo_sin_secretos_y_env_ignorado",
                      SEG + "test_R06_buscador_detecta_una_llave_plantada",
                      API + "test_modelo_real_sin_llave_responde_503"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": None,
        "motivo_residual": "Depende de que nadie copie la llave a mano en un archivo versionado (el buscador lo detecta)",
    },
    {
        "id": "R-07",
        "riesgo": "Datos personales o contenido de la pregunta en logs o enviados al modelo",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "redactar_pii (RUT, correo, telefono) antes del modelo; logs con largo + huella; "
                      "422 sin eco de lo enviado",
        "evidencia": [SEG + "test_A05_datos_personales_no_llegan_al_modelo_ni_a_los_logs",
                      G2 + "test_3_logs_sin_contenido_crudo",
                      API + "test_cada_respuesta_trae_trace_id_y_el_log_no_guarda_la_pregunta",
                      API + "test_422_no_devuelve_lo_que_envio_el_usuario"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": None,
        "motivo_residual": "La redaccion cubre formatos conocidos; un dato personal sin formato fijo (un nombre) "
                           "puede llegar al modelo, pero nunca a los logs",
    },
    {
        "id": "R-08",
        "riesgo": "Archivo malicioso o enorme: no-PDF, ruta en el nombre, tamano excesivo",
        "probabilidad": 2, "impacto": 2,
        "mitigacion": "Limite 10 MB (413), firma %PDF (422), nombre reducido a basename, errores con formato comun",
        "evidencia": [API + "test_pdf_demasiado_grande_responde_413",
                      SEG + "test_A06_nombre_de_archivo_con_ruta_no_escapa_de_la_carpeta",
                      API + "test_cuerpo_con_bytes_invalidos_usa_el_formato_comun",
                      MINI + "test_leer_pdf_rechaza_no_pdf"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": None,
        "motivo_residual": "El PDF se envia al modelo tal cual; no se analiza su contenido activo",
    },
    {
        "id": "R-09",
        "riesgo": "Falla interna o del proveedor que se muestra como exito o filtra detalles",
        "probabilidad": 3, "impacto": 2,
        "mitigacion": "Reintentos limitados; error del RAG = 503 modelo_no_disponible (nunca 200); 500 generico "
                      "sin traza; trace_id para correlacionar",
        "evidencia": [API + "test_error_del_rag_no_se_devuelve_como_200",
                      API + "test_500_es_generico_y_no_filtra_detalles",
                      RAG + "test_pregunta_vacia_no_lanza_excepcion",
                      G2 + "test_1_pipeline_sin_excepciones"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": None,
        "motivo_residual": "Si Gemini cae, la app no responde preguntas (falla honesta, no hay respaldo)",
    },
    {
        "id": "R-10",
        "riesgo": "En modo simulado la recuperacion lexica trae fragmentos equivocados y se rechazan preguntas validas",
        "probabilidad": 3, "impacto": 1,
        "mitigacion": "El modo simulado es solo para demo/pruebas; en real se usan embeddings de Gemini",
        "evidencia": [SEG + "test_limite_recuperacion_simulada_confunde_vence_con_vencido"],
        "estado": "aceptado",
        "residual": "BAJO", "limitacion": "LIM-04",
        "motivo_residual": "Afecta solo al modo simulado; la respuesta cita su fuente pero puede no "
                           "responder lo preguntado (PASO-6 de la demo)",
    },
]


def inicial(r):
    p = r["probabilidad"] * r["impacto"]
    return "CRITICO" if p >= 8 else "ALTO" if p >= 6 else "MEDIO" if p >= 3 else "BAJO"
