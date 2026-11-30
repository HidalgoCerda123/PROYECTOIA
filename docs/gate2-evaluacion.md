# Gate 2: calidad de recuperación, costo y latencia

## Calidad de recuperación (medida sobre mi corpus)

Script: [src/evaluar_recuperacion.py](../src/evaluar_recuperacion.py). Conjunto de prueba: 17 preguntas que sí están en el corpus (cada una con el archivo que la respalda) y 3 fuera del corpus (deben quedar sin contexto). Se recuperan K=4 fragmentos y se evalúan las **fuentes** (archivos) que pasan el filtro de inyección y el umbral.

- Precisión = fuentes correctas recuperadas / fuentes recuperadas.
- Exhaustividad = fuentes correctas recuperadas / fuentes esperadas.

| Embeddings | Umbral | Precisión | Exhaustividad | Rechazo fuera de corpus |
|---|---|---|---|---|
| Gemini (`gemini-embedding-001`), **real** | 0,70 | **0,76** | **1,00** | 3/3 |
| Locales (bolsa de palabras), **simulado** | 0,20 | 0,54 | 1,00 | 3/3 |

Detalle por pregunta: `docs/evaluacion_recuperacion_real.json` y `docs/evaluacion_recuperacion_simulado.json`. Para repetirlo: `python src/evaluar_recuperacion.py real`.

**Cómo se eligió el umbral** (barrido con Gemini, precisión / exhaustividad / rechazo): 0,55 → 0,40 / 1,00 / 3/3; 0,66 → 0,54 / 1,00 / 3/3; **0,70 → 0,76 / 1,00 / 3/3**; 0,72 → 0,75 / 0,94 / 3/3; 0,74 → 0,68 / 0,77 / 3/3. Con 0,70 no se pierde exhaustividad y se obtiene la mayor precisión.

**Cómo leer estas cifras:**
- Las preguntas las escribí yo mismo y el umbral se afinó sobre ese mismo conjunto, así que la cifra es optimista. No es una medición independiente.
- Con 17 preguntas, una sola pregunta mal recuperada mueve la exhaustividad unos 6 puntos.
- Cada pregunta tiene una sola fuente esperada; un fragmento de otro archivo que también sirviera cuenta como error de precisión.
- Los embeddings locales son una aproximación para trabajar sin red; su precisión más baja es esperable.

## Costo y latencia

Instrumentado por consulta: tiempos de recuperación, generación y total; tokens de entrada y salida; costo en USD. Cada consulta queda en `logs/consumo.jsonl` con su `trace_id`.

### Corrida REAL (API de Gemini, 2026-11-30)

Modelo de generación `gemini-3.5-flash-lite`; precios US$ 0,30 / 2,50 por millón de tokens (entrada / salida), los de `docs/desicion-arquitectura.md`. Índice de 18 fragmentos creado la primera vez en 8,2 s (7 archivos, embeddings reales); las siguientes ejecuciones lo reutilizan.

| Pregunta (tema) | Recuperación | Generación | Total | Tokens entrada / salida | Costo (US$) |
|---|---|---|---|---|---|
| Documentos para renovar el permiso | 1.173 ms | 1.168 ms | 2.343 ms | 534 / 30 | 0,000238 |
| Desde cuándo rige el SOAP | 1.185 ms | 1.555 ms | 2.742 ms | 406 / 27 | 0,000191 |
| Revisión técnica con solo mes y año | 537 ms | 1.287 ms | 1.827 ms | 584 / 67 | 0,000345 |
| Días de aviso antes de un vencimiento | 1.176 ms | 1.367 ms | 2.544 ms | 580 / 39 | 0,000274 |
| Formatos de patente | 1.066 ms | 1.545 ms | 2.613 ms | 521 / 69 | 0,000330 |
| **Promedio** | **1.027 ms** | **1.384 ms** | **2.414 ms** | 525 / 46 | **0,000275** |

Una pregunta fuera de corpus se rechazó sin llamar al modelo de generación: 992 ms y US$ 0,00000075 (solo el embedding de la consulta).

Proyección: unos US$ 0,28 por cada 1.000 consultas. El costo de embeddings de la consulta (≈20 tokens) es despreciable y usa un precio de referencia que conviene verificar en la página de Gemini. No se midió el costo del embedding al indexar.

La mayor parte del tiempo es red hacia la API (recuperación ≈ 1 s porque hay que calcular el embedding de la pregunta remotamente). Son 5 consultas: sirven como orden de magnitud, no como percentiles.

### Corrida SIMULADA (sin red; modelo simulado, cifras estimadas)

`FLOTAPP_MODO=simulado python src/servicio_rag.py preguntar`: 233 ms para indexar los 7 archivos, 10 ms por consulta de punta a punta. Tokens estimados como caracteres/4 y costo calculado con los mismos precios: **no es costo ni latencia real** y queda marcado `simulado: true` en `logs/consumo.jsonl`.

## Checklist operativo

- [x] Índice persistido en `indice/<modo>/` y reutilizado; actualización incremental por hash (`sincronizar_indice`).
- [x] Cada consulta registra latencia por etapa y costo.
- [x] Reintentos acotados (3) ante 429/500/503/timeout.
- [x] Logs JSON con `trace_id` en todas las etapas; sin pregunta ni documentos.
- [ ] No hay alerta automática por exceso de consumo (solo registro).
