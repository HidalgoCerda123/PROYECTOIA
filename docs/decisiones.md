# Decisiones técnicas — FLOTAPP

Cada decisión dice qué se eligió, qué se descartó y qué se pierde. Las limitaciones que dejan están en
[limitaciones.md](limitaciones.md) y los riesgos en [matriz_riesgos.md](matriz_riesgos.md).

### D-01 — Gemini lee el PDF completo; el código propio guarda y calcula
- **Elegido:** `gemini-3.5-flash-lite` recibe el PDF y devuelve patente, tipo y vencimiento con `responseSchema`. Estados y resumen los calcula Python ([desicion-arquitectura.md](desicion-arquitectura.md)).
- **Descartado:** OCR local + reglas (falla con fotos y escaneos) y pedirle al modelo el resumen (fechas inventables).
- **Costo:** depende de un proveedor externo (LIM-08) y el modelo puede leer mal (R-01, R-02).

### D-02 — RAG con citas en vez de ajuste fino para las preguntas
- **Elegido:** recuperación sobre `corpus/` (Chroma persistente) y respuesta que cita `[archivo.md]`.
- **Descartado:** fine-tuning: caro, no cita fuentes y hay que reentrenar si cambia la norma.
- **Costo:** precisión de recuperación 0,76 (LIM-01) y corpus mantenido a mano (LIM-06).

### D-03 — Modo simulado por omisión y 503 honesto en modo real sin llave
- **Elegido:** `FLOTAPP_MODO=simulado` (embeddings locales, extractor y modelo simulados) para demo y pruebas sin red; `compose.yaml` arranca así. En `real` sin `GEMINI_API_KEY` la API responde 503 `modelo_no_disponible`.
- **Descartado:** respuestas simuladas como respaldo en modo real: esconderían una caída como si fuera una respuesta.
- **Costo:** la recuperación simulada es léxica y peor (LIM-04).

### D-04 — Aprobación humana antes de cambiar una fecha registrada
- **Elegido:** si un PDF trae otra fecha para un documento ya registrado, `POST /documentos` responde **409** `requiere_aprobacion` con un id; el grafo LangGraph queda en pausa (`interrupt()`, checkpoint SQLite) y solo `POST /aprobaciones/{id}` con `aprobar: true` aplica el cambio.
- **Descartado:** reemplazar automáticamente (R-01: se pierde una fecha correcta por una mala lectura) y pedir aprobación siempre (más fricción).
- **Costo:** el primer registro entra sin revisión (LIM-05).

### D-05 — Errores con un único formato y sin eco de la entrada
- **Elegido:** todo error es `{"codigo", "mensaje"}` (+ `datos` en el 409); 422 sin devolver lo enviado; 500 genérico; `X-Trace-Id` en cada respuesta y en el log.
- **Descartado:** los errores por omisión de FastAPI (repiten la entrada del usuario, formato distinto por tipo de error).
- **Costo:** el detalle técnico solo está en el log del servidor, correlacionado por `trace_id`.

### D-06 — Validar la patente que devuelve el modelo
- **Elegido:** tras el hallazgo I-11 (Gemini devolvió `"NULL"` ante un PDF ilegible y se registró), la patente extraída debe tener formato chileno o se responde 422 `documento_ilegible`.
- **Descartado:** confiar en el esquema JSON del modelo (garantiza el tipo, no el contenido).
- **Costo:** una patente inventada con formato válido no se detecta (LIM-05).

### D-07 — Patente sin distinguir mayúsculas
- **Elegido:** `abcd12`, ` ABCD12 ` y `ABCD12` son el mismo vehículo (se normaliza a mayúsculas). Escenarios MP-01 y MP-07 de la [matriz de pruebas](matriz_pruebas.md).
- **Descartado:** rechazar minúsculas con 422: castiga al usuario por algo que no cambia el significado.

### D-08 — Filtros de seguridad antes del modelo, no después
- **Elegido:** inyección y PII se filtran en la pregunta y en `page_content` antes de llamar al modelo (un ataque detectado no gasta tokens); la red de fundamentación revisa la salida.
- **Descartado:** solo instrucciones en el prompt.
- **Costo:** filtro por patrones (LIM-02) y fundamentación sin semántica (LIM-03).

### D-09 — Interfaz web mínima servida por un proxy de la biblioteca estándar
- **Elegido:** `interfaz/servidor.py` (sin dependencias) sirve una página y reenvía `/api/*` a la API; la página usa `textContent` (sin HTML del servidor).
- **Descartado:** un framework de frontend (build, dependencias) y CORS abierto en la API.
- **Costo:** interfaz básica, sin estado ni sesiones.

### D-10 — Imagen `python:3.14-slim`, dependencias fijadas y usuario sin privilegios
- **Elegido:** la misma versión de Python del desarrollo; `requirements.txt` (directas) + `constraints.txt` (todas fijadas); dependencias antes del código para aprovechar la caché; usuario uid 10001; `HEALTHCHECK /salud`; la llave solo por entorno.
- **Descartado:** `python:3.11-slim`: el freeze del desarrollo no se probó en esa versión.
- **Costo:** imagen grande (≈930 MB) por `chromadb`/`onnxruntime`.
