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
FUN = "tests/test_funciones.py::"

RIESGOS = [
    {
        "id": "R-01",
        "riesgo": "El modelo lee mal una fecha y se reemplaza una fecha correcta ya registrada "
                  "(el vehiculo circula con un documento vencido sin alerta)",
        "probabilidad": 2, "impacto": 4,
        "mitigacion": "Nada se registra sin que una persona revise lo leido (borrador 202 -> confirmar); la "
                      "fecha se compara con el calendario legal y se advierte si no calza; un cambio de fecha "
                      "queda en pausa (409, LangGraph + SQLite) hasta que el DUENO lo aprueba",
        "evidencia": [API + "test_pdf_nuevo_queda_en_borrador_y_se_registra_al_confirmar",
                      FUN + "test_la_correccion_humana_es_lo_que_se_guarda_y_cuenta_en_las_metricas",
                      FUN + "test_advertencia_cuando_la_fecha_no_calza_con_el_calendario_legal",
                      API + "test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar",
                      API + "test_rechazo_humano_mantiene_la_fecha",
                      RAG + "test_pausa_sobrevive_a_reiniciar_el_proceso"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": "LIM-05",
        "motivo_residual": "Quien revisa puede confirmar sin mirar (complacencia); la tasa de correccion en "
                           "/metricas/lectura permite detectarlo",
    },
    {
        "id": "R-02",
        "riesgo": "El modelo inventa una patente ante un PDF ilegible y se crea un vehiculo falso",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "La patente extraida debe cumplir el formato chileno; si no, 422 documento_ilegible "
                      "(hallazgo I-11 en modo real: Gemini devolvio 'NULL' y se registraba). Ademas la persona "
                      "ve y corrige la patente antes de guardar",
        "evidencia": [API + "test_patente_inventada_por_el_modelo_no_se_registra",
                      MINI + "test_patente_invalida",
                      FUN + "test_confirmar_con_patente_invalida_o_licencia_sin_titular_es_422"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": "LIM-05",
        "motivo_residual": "Una patente inventada con formato valido solo la detecta la persona que revisa",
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
        "mitigacion": ".env ignorado por git y por .dockerignore; llaves (Gemini, clave del correo, clave del dueno) solo "
                      "por entorno; buscar_secretos.py bloquea la entrega; sin llave el modo real responde 503",
        "evidencia": [SEG + "test_R06_repo_sin_secretos_y_env_ignorado",
                      SEG + "test_R06_buscador_detecta_una_llave_plantada",
                      API + "test_modelo_real_sin_llave_responde_503",
                      SEG + "test_A12_la_clave_del_correo_no_sale_en_logs_ni_errores"],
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
        "mitigacion": "Limite 10 MB (413), firma PDF/JPG/PNG que debe calzar con la extension (422), original "
                      "guardado con su sha256 como nombre (nunca el nombre del usuario), errores con formato comun",
        "evidencia": [API + "test_pdf_demasiado_grande_responde_413",
                      FUN + "test_png_con_extension_pdf_se_rechaza",
                      SEG + "test_A06_nombre_de_archivo_con_ruta_no_escapa_de_la_carpeta",
                      API + "test_cuerpo_con_bytes_invalidos_usa_el_formato_comun",
                      MINI + "test_leer_pdf_rechaza_no_pdf"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": None,
        "motivo_residual": "El archivo se envia al modelo tal cual; no se analiza su contenido activo",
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
    {
        "id": "R-11",
        "riesgo": "Acceso no autorizado a la flota (sin sesion, token robado o clave adivinada)",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "Todo salvo /salud exige sesion (Bearer); claves PBKDF2 con sal; tokens aleatorios guardados "
                      "solo como huella; 5 fallos bloquean el usuario (429); cerrar sesion invalida el token",
        "evidencia": [SEG + "test_A08_fuerza_bruta_bloquea_el_usuario",
                      SEG + "test_A09_claves_y_tokens_nunca_quedan_en_claro",
                      SEG + "test_A11_cerrar_sesion_invalida_el_token",
                      SEG + "test_A13_el_primer_uso_no_sirve_para_tomar_una_flota_con_dueno",
                      API + "test_caso"],
        "estado": "mitigado",
        "residual": "MEDIO", "limitacion": "LIM-07",
        "motivo_residual": "Sin HTTPS propio: en una red compartida el token viaja en claro; no exponer a internet "
                           "sin un proxy con TLS. En una instalacion nueva sin FLOTAPP_ADMIN_CLAVE, quien abra "
                           "primero la pagina crea el dueno (una sola vez)",
    },
    {
        "id": "R-12",
        "riesgo": "Un encargado se da permisos de dueno o aprueba sus propios cambios de fecha",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "Roles verificados en el servidor en cada ruta: aprobar, enviar avisos, crear usuarios y ver "
                      "historial son solo del dueno (403); cada accion queda en el historial con su usuario",
        "evidencia": [SEG + "test_A10_el_encargado_no_puede_crear_usuarios_ni_subirse_de_rol",
                      API + "test_solo_el_dueno_decide_un_cambio_de_fecha",
                      FUN + "test_historial_registra_quien_hizo_cada_cambio"],
        "estado": "mitigado",
        "residual": "BAJO", "limitacion": None,
        "motivo_residual": "Un dueno puede aprobar sus propios cambios (no hay doble firma)",
    },
    {
        "id": "R-13",
        "riesgo": "Un recordatorio no llega (el servidor de correo lo rechaza, cae en spam o el proceso se detiene) y un documento vence",
        "probabilidad": 2, "impacto": 3,
        "mitigacion": "Un aviso que falla no se marca como enviado y se reintenta; los umbrales se calculan cada vez "
                      "(si el proceso estuvo detenido, al volver manda el que corresponde); la interfaz muestra "
                      "los pendientes y el estado de la flota sin depender del canal",
        "evidencia": [SEG + "test_A12_la_clave_del_correo_no_sale_en_logs_ni_errores",
                      FUN + "test_cada_aviso_se_envia_una_sola_vez_a_la_bandeja",
                      FUN + "test_umbrales_de_aviso",
                      FUN + "test_el_proceso_programado_corre_una_vez_sin_sesion"],
        "estado": "mitigado parcialmente",
        "residual": "MEDIO", "limitacion": "LIM-11",
        "motivo_residual": "Si el contenedor de recordatorios se detiene, nadie recibe un aviso de que no hay avisos",
    },
    {
        "id": "R-14",
        "riesgo": "Datos de la flota o de conductores salen a un tercero (correo, Gemini) o quedan expuestos en el volumen",
        "probabilidad": 2, "impacto": 2,
        "mitigacion": "El correo solo lleva patente (o nombre del titular), tipo y fecha, va cifrado al servidor (STARTTLS/SSL); de una licencia solo se guarda el "
                      "nombre (nunca el RUT); originales accesibles solo con sesion; al asistente solo se le "
                      "envia el resumen de la flota cuando la pregunta es sobre ella, nunca en preguntas generales",
        "evidencia": [FUN + "test_los_avisos_llegan_en_un_solo_correo",
                      FUN + "test_una_pregunta_general_no_mezcla_datos_de_la_flota",
                      FUN + "test_licencia_se_registra_por_titular_y_se_renueva",
                      SEG + "test_A06_nombre_de_archivo_con_ruta_no_escapa_de_la_carpeta"],
        "estado": "aceptado con control",
        "residual": "MEDIO", "limitacion": "LIM-10",
        "motivo_residual": "Los originales (que si traen RUT y foto) se guardan sin cifrar en el volumen",
    },
]


def inicial(r):
    p = r["probabilidad"] * r["impacto"]
    return "CRITICO" if p >= 8 else "ALTO" if p >= 6 else "MEDIO" if p >= 3 else "BAJO"
