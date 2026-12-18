# Matriz de riesgos — FLOTAPP

Generado por `python verificar_riesgos.py` desde `riesgos.py`. Ordenado por riesgo **residual** (el que queda con la mitigación funcionando). Cada mitigación tiene evidencia ejecutable (ids de pytest); las pruebas `test_limite_*` fijan una limitación declarada en [limitaciones.md](limitaciones.md).

Evidencia ejecutada: `41 passed in 2.75s`

| Id | Riesgo | Prob. | Impacto | Inicial | Mitigación | Estado | Residual | Por qué queda ese residual |
|---|---|---|---|---|---|---|---|---|
| R-01 | El modelo lee mal una fecha y se reemplaza una fecha correcta ya registrada (el vehiculo circula con un documento vencido sin alerta) | Media | Muy alto | CRITICO | Fecha ISO validada; un cambio de fecha responde 409 y queda en pausa (LangGraph + SQLite) hasta que una persona aprueba en /aprobaciones/{id}; rechazar mantiene la fecha | mitigado | **MEDIO** | El PRIMER registro de un documento no pide aprobacion: una fecha mal leida entra sin revision (la persona la ve en el resumen) (LIM-05) |
| R-02 | El modelo inventa una patente ante un PDF ilegible y se crea un vehiculo falso | Media | Alto | ALTO | La patente extraida debe cumplir el formato chileno; si no, 422 documento_ilegible (hallazgo I-11 en modo real: Gemini devolvio 'NULL' y se registraba) | mitigado | **MEDIO** | Una patente inventada CON formato valido no se distingue de una real (LIM-05) |
| R-03 | Inyeccion de prompt en la pregunta o en un documento del corpus | Media | Alto | ALTO | Filtro de patrones sobre la pregunta (rechazo sin llamar al modelo) y sobre page_content; contexto delimitado y prompt v2 | mitigado parcialmente | **MEDIO** | El filtro es por patrones: una inyeccion parafraseada pasa (A-07) (LIM-02) |
| R-04 | Alucinacion: respuesta con fuente, cifra o fecha inventada | Media | Alto | ALTO | Umbral de relevancia + rechazo fijo sin contexto; red de fundamentacion: la fuente citada debe estar recuperada y cada cifra/fecha debe aparecer en el contexto | mitigado parcialmente | **MEDIO** | Una afirmacion falsa sin cifras ni fechas pasa la red (H-04) (LIM-03) |
| R-05 | Informacion legal desactualizada o incorrecta (el corpus no es normativa oficial) | Media | Alto | ALTO | Cada respuesta cita [archivo.md] para que la persona verifique; el corpus solo cambia por commit revisado | aceptado con control | **MEDIO** | Nadie revisa el corpus contra la ley automaticamente (LIM-06) |
| R-07 | Datos personales o contenido de la pregunta en logs o enviados al modelo | Media | Alto | ALTO | redactar_pii (RUT, correo, telefono) antes del modelo; logs con largo + huella; 422 sin eco de lo enviado | mitigado | **BAJO** | La redaccion cubre formatos conocidos; un dato personal sin formato fijo (un nombre) puede llegar al modelo, pero nunca a los logs |
| R-09 | Falla interna o del proveedor que se muestra como exito o filtra detalles | Alta | Medio | ALTO | Reintentos limitados; error del RAG = 503 modelo_no_disponible (nunca 200); 500 generico sin traza; trace_id para correlacionar | mitigado | **BAJO** | Si Gemini cae, la app no responde preguntas (falla honesta, no hay respaldo) |
| R-06 | Filtracion de GEMINI_API_KEY (repo, imagen, URL o logs) | Baja | Alto | MEDIO | .env ignorado por git y por .dockerignore; llave solo por entorno y en header; buscar_secretos.py bloquea la entrega; sin llave el modo real responde 503 | mitigado | **BAJO** | Depende de que nadie copie la llave a mano en un archivo versionado (el buscador lo detecta) |
| R-08 | Archivo malicioso o enorme: no-PDF, ruta en el nombre, tamano excesivo | Media | Medio | MEDIO | Limite 10 MB (413), firma %PDF (422), nombre reducido a basename, errores con formato comun | mitigado | **BAJO** | El PDF se envia al modelo tal cual; no se analiza su contenido activo |
| R-10 | En modo simulado la recuperacion lexica trae fragmentos equivocados y se rechazan preguntas validas | Alta | Bajo | MEDIO | El modo simulado es solo para demo/pruebas; en real se usan embeddings de Gemini | aceptado | **BAJO** | Afecta solo al modo simulado; la respuesta cita su fuente pero puede no responder lo preguntado (PASO-6 de la demo) (LIM-04) |

## Evidencia por riesgo

**R-01**
- `tests/test_api.py::test_cambio_de_fecha_pausa_y_se_aplica_solo_al_aprobar` — pasa
- `tests/test_api.py::test_rechazo_humano_mantiene_la_fecha` — pasa
- `tests/test_miniapp.py::test_interpretar_fecha_invalida` — pasa
- `tests/test_rag.py::test_pausa_sobrevive_a_reiniciar_el_proceso` — pasa

**R-02**
- `tests/test_api.py::test_patente_inventada_por_el_modelo_no_se_registra` — pasa
- `tests/test_miniapp.py::test_patente_invalida` — pasa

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

**R-06**
- `tests/test_seguridad.py::test_R06_repo_sin_secretos_y_env_ignorado` — pasa
- `tests/test_seguridad.py::test_R06_buscador_detecta_una_llave_plantada` — pasa
- `tests/test_api.py::test_modelo_real_sin_llave_responde_503` — pasa

**R-08**
- `tests/test_api.py::test_pdf_demasiado_grande_responde_413` — pasa
- `tests/test_seguridad.py::test_A06_nombre_de_archivo_con_ruta_no_escapa_de_la_carpeta` — pasa
- `tests/test_api.py::test_cuerpo_con_bytes_invalidos_usa_el_formato_comun` — pasa
- `tests/test_miniapp.py::test_leer_pdf_rechaza_no_pdf` — pasa

**R-10**
- `tests/test_seguridad.py::test_limite_recuperacion_simulada_confunde_vence_con_vencido` — pasa
