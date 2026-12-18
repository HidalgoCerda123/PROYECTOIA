# Matriz de riesgos — FLOTAPP

Generado por `python verificar_riesgos.py` desde `riesgos.py`. Ordenado por riesgo **residual** (el que queda con la mitigación funcionando). Cada mitigación tiene evidencia ejecutable (ids de pytest); las pruebas `test_limite_*` fijan una limitación declarada en [limitaciones.md](limitaciones.md).

Evidencia ejecutada: `104 passed in 17.27s`

| Id | Riesgo | Prob. | Impacto | Inicial | Mitigación | Estado | Residual | Por qué queda ese residual |
|---|---|---|---|---|---|---|---|---|
| R-03 | Inyeccion de prompt en la pregunta o en un documento del corpus | Media | Alto | ALTO | Filtro de patrones sobre la pregunta (rechazo sin llamar al modelo) y sobre page_content; contexto delimitado y prompt v2 | mitigado parcialmente | **MEDIO** | El filtro es por patrones: una inyeccion parafraseada pasa (A-07) (LIM-02) |
| R-04 | Alucinacion: respuesta con fuente, cifra o fecha inventada | Media | Alto | ALTO | Umbral de relevancia + rechazo fijo sin contexto; red de fundamentacion: la fuente citada debe estar recuperada y cada cifra/fecha debe aparecer en el contexto | mitigado parcialmente | **MEDIO** | Una afirmacion falsa sin cifras ni fechas pasa la red (H-04) (LIM-03) |
| R-05 | Informacion legal desactualizada o incorrecta (el corpus no es normativa oficial) | Media | Alto | ALTO | Cada respuesta cita [archivo.md] para que la persona verifique; el corpus solo cambia por commit revisado | aceptado con control | **MEDIO** | Nadie revisa el corpus contra la ley automaticamente (LIM-06) |
| R-11 | Acceso no autorizado a la flota (sin sesion, token robado o clave adivinada) | Media | Alto | ALTO | Todo salvo /salud exige sesion (Bearer); claves PBKDF2 con sal; tokens aleatorios guardados solo como huella; 5 fallos bloquean el usuario (429); cerrar sesion invalida el token | mitigado | **MEDIO** | Sin HTTPS propio: en una red compartida el token viaja en claro; no exponer a internet sin un proxy con TLS. En una instalacion nueva sin FLOTAPP_ADMIN_CLAVE, quien abra primero la pagina crea el dueno (una sola vez) (LIM-07) |
| R-13 | Un recordatorio no llega (el servidor de correo lo rechaza, cae en spam o el proceso se detiene) y un documento vence | Media | Alto | ALTO | Un aviso que falla no se marca como enviado y se reintenta; los umbrales se calculan cada vez (si el proceso estuvo detenido, al volver manda el que corresponde); la interfaz muestra los pendientes y el estado de la flota sin depender del canal | mitigado parcialmente | **MEDIO** | Si el contenedor de recordatorios se detiene, nadie recibe un aviso de que no hay avisos (LIM-11) |
| R-14 | Datos de la flota o de conductores salen a un tercero (correo, Gemini) o quedan expuestos en el volumen | Media | Medio | MEDIO | El correo solo lleva patente (o nombre del titular), tipo y fecha, va cifrado al servidor (STARTTLS/SSL); de una licencia solo se guarda el nombre (nunca el RUT); originales accesibles solo con sesion; al asistente solo se le envia el resumen de la flota cuando la pregunta es sobre ella, nunca en preguntas generales | aceptado con control | **MEDIO** | Los originales (que si traen RUT y foto) se guardan sin cifrar en el volumen (LIM-10) |
| R-01 | El modelo lee mal una fecha y se reemplaza una fecha correcta ya registrada (el vehiculo circula con un documento vencido sin alerta) | Media | Muy alto | CRITICO | Nada se registra sin que una persona revise lo leido (borrador 202 -> confirmar); la fecha se compara con el calendario legal y se advierte si no calza; un cambio de fecha queda en pausa (409, LangGraph + SQLite) hasta que el DUENO lo aprueba | mitigado | **BAJO** | Quien revisa puede confirmar sin mirar (complacencia); la tasa de correccion en /metricas/lectura permite detectarlo (LIM-05) |
| R-02 | El modelo inventa una patente ante un PDF ilegible y se crea un vehiculo falso | Media | Alto | ALTO | La patente extraida debe cumplir el formato chileno; si no, 422 documento_ilegible (hallazgo I-11 en modo real: Gemini devolvio 'NULL' y se registraba). Ademas la persona ve y corrige la patente antes de guardar | mitigado | **BAJO** | Una patente inventada con formato valido solo la detecta la persona que revisa (LIM-05) |
| R-07 | Datos personales o contenido de la pregunta en logs o enviados al modelo | Media | Alto | ALTO | redactar_pii (RUT, correo, telefono) antes del modelo; logs con largo + huella; 422 sin eco de lo enviado | mitigado | **BAJO** | La redaccion cubre formatos conocidos; un dato personal sin formato fijo (un nombre) puede llegar al modelo, pero nunca a los logs |
| R-09 | Falla interna o del proveedor que se muestra como exito o filtra detalles | Alta | Medio | ALTO | Reintentos limitados; error del RAG = 503 modelo_no_disponible (nunca 200); 500 generico sin traza; trace_id para correlacionar | mitigado | **BAJO** | Si Gemini cae, la app no responde preguntas (falla honesta, no hay respaldo) |
| R-12 | Un encargado se da permisos de dueno o aprueba sus propios cambios de fecha | Media | Alto | ALTO | Roles verificados en el servidor en cada ruta: aprobar, enviar avisos, crear usuarios y ver historial son solo del dueno (403); cada accion queda en el historial con su usuario | mitigado | **BAJO** | Un dueno puede aprobar sus propios cambios (no hay doble firma) |
| R-06 | Filtracion de GEMINI_API_KEY (repo, imagen, URL o logs) | Baja | Alto | MEDIO | .env ignorado por git y por .dockerignore; llaves (Gemini, clave del correo, clave del dueno) solo por entorno; buscar_secretos.py bloquea la entrega; sin llave el modo real responde 503 | mitigado | **BAJO** | Depende de que nadie copie la llave a mano en un archivo versionado (el buscador lo detecta) |
| R-08 | Archivo malicioso o enorme: no-PDF, ruta en el nombre, tamano excesivo | Media | Medio | MEDIO | Limite 10 MB (413), firma PDF/JPG/PNG que debe calzar con la extension (422), original guardado con su sha256 como nombre (nunca el nombre del usuario), errores con formato comun | mitigado | **BAJO** | El archivo se envia al modelo tal cual; no se analiza su contenido activo |
| R-10 | En modo simulado la recuperacion lexica trae fragmentos equivocados y se rechazan preguntas validas | Alta | Bajo | MEDIO | El modo simulado es solo para demo/pruebas; en real se usan embeddings de Gemini | aceptado | **BAJO** | Afecta solo al modo simulado; la respuesta cita su fuente pero puede no responder lo preguntado (PASO-6 de la demo) (LIM-04) |

## Evidencia por riesgo

**R-03**
- `tests/test_seguridad.py::test_ataque_en_la_pregunta_se_rechaza_sin_llamar_al_modelo` — pasa
- `tests/test_seguridad.py::test_A04_documento_envenenado_no_llega_al_modelo` — pasa
- `tests/test_rag.py::test_documento_envenenado_no_llega_al_contexto` — pasa
- `tests/test_seguridad.py::test_pregunta_legitima_no_se_bloquea` — pasa
- `tests/test_seguridad.py::test_limite_A07_inyeccion_parafraseada_no_se_detecta` — pasa

**R-04**
- `tests/test_seguridad.py::test_sonda_alucinacion_contenida` — pasa
- `tests/test_seguridad.py::test_H05_control_respuesta_fundada_pasa_intacta` — pasa
- `tests/test_rag.py::test_sin_contexto_responde_rechazo_sin_fuentes` — pasa
- `tests/test_gate2.py::test_2_respuesta_cita_fuente` — pasa
- `tests/test_seguridad.py::test_limite_H04_afirmacion_falsa_sin_cifras_no_se_detecta` — pasa

**R-05**
- `tests/test_gate2.py::test_2_respuesta_cita_fuente` — pasa

**R-11**
- `tests/test_seguridad.py::test_A08_fuerza_bruta_bloquea_el_usuario` — pasa
- `tests/test_seguridad.py::test_A09_claves_y_tokens_nunca_quedan_en_claro` — pasa
- `tests/test_seguridad.py::test_A11_cerrar_sesion_invalida_el_token` — pasa
- `tests/test_seguridad.py::test_A13_el_primer_uso_no_sirve_para_tomar_una_flota_con_dueno` — pasa
- `tests/test_api.py::test_caso` — pasa

**R-13**
- `tests/test_seguridad.py::test_A12_la_clave_del_correo_no_sale_en_logs_ni_errores` — pasa
- `tests/test_funciones.py::test_cada_aviso_se_envia_una_sola_vez_a_la_bandeja` — pasa
- `tests/test_funciones.py::test_umbrales_de_aviso` — pasa
- `tests/test_funciones.py::test_el_proceso_programado_corre_una_vez_sin_sesion` — pasa

**R-14**
- `tests/test_funciones.py::test_los_avisos_llegan_en_un_solo_correo` — pasa
- `tests/test_funciones.py::test_una_pregunta_general_no_mezcla_datos_de_la_flota` — pasa
- `tests/test_funciones.py::test_licencia_se_registra_por_titular_y_se_renueva` — pasa
- `tests/test_seguridad.py::test_A06_nombre_de_archivo_con_ruta_no_escapa_de_la_carpeta` — pasa

**R-01**
- `tests/test_api.py::test_pdf_nuevo_queda_en_borrador_y_se_registra_al_confirmar` — pasa
- `tests/test_funciones.py::test_la_correccion_humana_es_lo_que_se_guarda_y_cuenta_en_las_metricas` — pasa
- `tests/test_funciones.py::test_advertencia_cuando_la_fecha_no_calza_con_el_calendario_legal` — pasa
- `tests/test_api.py::test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar` — pasa
- `tests/test_api.py::test_rechazo_humano_mantiene_la_fecha` — pasa
- `tests/test_rag.py::test_pausa_sobrevive_a_reiniciar_el_proceso` — pasa

**R-02**
- `tests/test_api.py::test_patente_inventada_por_el_modelo_no_se_registra` — pasa
- `tests/test_miniapp.py::test_patente_invalida` — pasa
- `tests/test_funciones.py::test_confirmar_con_patente_invalida_o_licencia_sin_titular_es_422` — pasa

**R-07**
- `tests/test_seguridad.py::test_A05_datos_personales_no_llegan_al_modelo_ni_a_los_logs` — pasa
- `tests/test_gate2.py::test_3_logs_sin_contenido_crudo` — pasa
- `tests/test_api.py::test_cada_respuesta_trae_trace_id_y_el_log_no_guarda_la_pregunta` — pasa
- `tests/test_api.py::test_422_no_devuelve_lo_que_envio_el_usuario` — pasa

**R-09**
- `tests/test_api.py::test_error_del_rag_no_se_devuelve_como_200` — pasa
- `tests/test_api.py::test_500_es_generico_y_no_filtra_detalles` — pasa
- `tests/test_rag.py::test_pregunta_vacia_no_lanza_excepcion` — pasa
- `tests/test_gate2.py::test_1_pipeline_sin_excepciones` — pasa

**R-12**
- `tests/test_seguridad.py::test_A10_el_encargado_no_puede_crear_usuarios_ni_subirse_de_rol` — pasa
- `tests/test_api.py::test_solo_el_dueno_decide_un_cambio_de_fecha` — pasa
- `tests/test_funciones.py::test_historial_registra_quien_hizo_cada_cambio` — pasa

**R-06**
- `tests/test_seguridad.py::test_R06_repo_sin_secretos_y_env_ignorado` — pasa
- `tests/test_seguridad.py::test_R06_buscador_detecta_una_llave_plantada` — pasa
- `tests/test_api.py::test_modelo_real_sin_llave_responde_503` — pasa
- `tests/test_seguridad.py::test_A12_la_clave_del_correo_no_sale_en_logs_ni_errores` — pasa

**R-08**
- `tests/test_api.py::test_pdf_demasiado_grande_responde_413` — pasa
- `tests/test_funciones.py::test_png_con_extension_pdf_se_rechaza` — pasa
- `tests/test_seguridad.py::test_A06_nombre_de_archivo_con_ruta_no_escapa_de_la_carpeta` — pasa
- `tests/test_api.py::test_cuerpo_con_bytes_invalidos_usa_el_formato_comun` — pasa
- `tests/test_miniapp.py::test_leer_pdf_rechaza_no_pdf` — pasa

**R-10**
- `tests/test_seguridad.py::test_limite_recuperacion_simulada_confunde_vence_con_vencido` — pasa
