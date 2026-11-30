# Gate 2: autoevaluación

Puntajes puestos por mí contra la rúbrica; la evidencia de cada uno está enlazada. Son una estimación, no una nota.

```python
mi_puntaje = {
    "pipeline_rag":              85,  # 25 %
    "seguridad_gobernanza":      82,  # 20 %
    "calidad_recuperacion":      75,  # 15 %
    "personalizacion":           85,  # 15 %
    "observabilidad":            85,  # 15 %
    "costo_latencia":            85,  # 10 %
}
promedio_ponderado = 0.25*85 + 0.20*82 + 0.15*75 + 0.15*85 + 0.15*85 + 0.10*85   # = 82.9
```

| Dimensión | Peso | Puntaje | Por qué ese puntaje |
|---|---|---|---|
| Pipeline RAG funcional | 25 % | 85 | Indexa, recupera y responde de punta a punta en modo real y simulado; índice persistido e incremental. Sin descontar: corpus pequeño (7 archivos). |
| Seguridad, versionado y gobernanza | 20 % | 82 | Filtro de inyección, prompts versionados, `interrupt()` real, matriz de 9 filas. Descuento: solo R1 tiene pausa en código (R2 a R5 dependen de revisión humana de proceso); el primer registro de un documento no pide aprobación. |
| Calidad de recuperación y citación | 15 % | 75 | Precisión 0,76 / exhaustividad 1,00 con Gemini, pero sobre 17 preguntas mías con el umbral afinado en el mismo conjunto. |
| Personalización justificada | 15 % | 85 | Matriz aplicada a mi caso, con la excepción (lectura de PDF) que sí justificaría ajustar. Los puntajes son juicio, no medición. |
| Observabilidad y trazabilidad | 15 % | 85 | JSON con `trace_id` en cada etapa, consumo por consulta, huellas en vez de texto. No hay correlación entre hilos (no se usan hilos). |
| Costo, latencia y checklist | 10 % | 85 | 5 corridas reales documentadas; no hay alertas de consumo ni percentiles. |

## Criterios no compensables

| Criterio | Cumple | Evidencia |
|---|---|---|
| Indexa, recupera y responde sin excepciones no capturadas | True | `test_1_pipeline_sin_excepciones`; `consultar` captura cualquier error y devuelve un mensaje controlado; corridas reales sin Traceback. |
| Cada respuesta cita la fuente que la respalda | True | `test_2_respuesta_cita_fuente`; `asegurar_citas` agrega las fuentes si el modelo no las cita; si no hay contexto, se rechaza sin fuentes inventadas. |
| Sin PII ni contenido crudo en logs | True | `test_3_logs_sin_contenido_crudo` a nivel DEBUG; `evento()` reduce textos largos a huellas. |
| Supervisión humana real con `interrupt()` / `Command(resume=...)` | True | `test_4_supervision_pausa_y_reanuda` y 3 pruebas más; ejecución real con `python src/supervision.py`. |

```python
no_compensables = {"sin_excepciones": True, "cita_fuente": True, "logs_sin_crudo": True, "supervision_real": True}
```

Promedio 82,9 ≥ 80 y los 4 cumplidos. El margen sobre 80 es corto (2,9 puntos): si la revisión baja la calidad de recuperación o gobernanza unos puntos, el promedio queda bajo el umbral.
