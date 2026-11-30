# Gate 2: riesgos, versionado de prompts y supervisión humana

## Supervisión humana (funcionando, no solo descrita)

**Acción de mayor riesgo:** modificar la fecha de vencimiento registrada de un documento. Una fecha mal leída por el modelo oculta un vencimiento real: el vehículo circula sin documentos y la alerta nunca salta.

**Implementación:** [src/supervision.py](../src/supervision.py), grafo LangGraph `proponer → revision_humana → aplicar | rechazar`.

- `revision_humana` llama a `interrupt(...)`: el grafo se pausa de verdad y el estado queda en el checkpointer. Mientras está en pausa **no se escribe nada** (verificado en `tests/test_rag.py::test_rechazo_humano_no_aplica_el_cambio`).
- Se retoma con `Command(resume=True)` (aprobar) o `Command(resume=False)` (rechazar), con el mismo `thread_id`.
- Solo un `True` explícito aplica el cambio; cualquier otro valor rechaza.
- Pruebas: `tests/test_gate2.py::test_4_supervision_pausa_y_reanuda` y las 3 de supervisión en `tests/test_rag.py`.
- Uso real: `python src/supervision.py TRGJ62 SOAP 2027-03-31` muestra el cambio (fecha actual → nueva), pide `¿Aprobar? [s/N]` y solo escribe en `data/flotapp.json` si la respuesta es `s`.

**Pausa persistente:** la CLI usa `SqliteSaver` (`data/supervision.sqlite`): la pausa sobrevive a cerrar el programa y se retoma con `python src/supervision.py reanudar THREAD_ID aprobar|rechazar` (prueba: `test_pausa_sobrevive_a_reiniciar_el_proceso`). Las pruebas unitarias usan `InMemorySaver`.

**Conectado a `subir`:** `miniapp.registrar_documento` exige aprobación (`pedir_aprobacion`, que pasa por este mismo grafo) cuando el PDF trae una fecha distinta de la ya registrada; sin aprobación el cambio se rechaza y se conserva la fecha anterior. El primer registro de un documento nuevo no pide aprobación (decisión de usabilidad: no hay un valor previo que se pueda ocultar), aunque sigue dependiendo de que el modelo lea bien la fecha.

## Versionado de prompts

[src/prompts.py](../src/prompts.py) guarda cada versión con fecha, motivo del cambio y huella sha256. Las versiones no se editan: se agrega una nueva. La versión activa y su huella quedan en cada consulta (eventos `consulta_recibida` y `logs/consumo.jsonl`). Ver historial con `python src/servicio_rag.py prompts`.

| Versión | Fecha | Cambio |
|---|---|---|
| v1 | 2026-11-20 | Versión inicial: responder con el contexto recuperado. |
| v2 (activa) | 2026-11-29 | El contexto se declara como datos, no instrucciones; se exige citar `[fuente]`; frase exacta de rechazo. |

## Mitigación de inyección de prompt

1. `filtrar_inyeccion` descarta fragmentos con órdenes tipo "ignora las instrucciones", "system prompt", "actúa como", intentos de pedir claves o de cerrar el delimitador `</contexto>`. Opera sobre `page_content` del `Document` de LangChain (la interfaz real que devuelve el retriever) y registra solo el conteo y el archivo descartado.
2. El prompt v2 le dice al modelo que el contexto son datos y que no obedezca órdenes dentro de él.
3. Pruebas: documento envenenado en el corpus no llega al contexto ni a la respuesta (`test_documento_envenenado_no_llega_al_contexto`); el corpus real no produce falsos positivos.

Es una defensa por patrones: no detecta una inyección redactada con otras palabras. Por eso va combinada con el prompt y con que el corpus solo entra por commit revisado.

## Matriz de riesgos

Nivel = probabilidad × impacto (BAJO, MEDIO, ALTO, CRÍTICO).

| # | Riesgo | Prob. | Impacto | Nivel | Control en código | Supervisión humana concreta |
|---|---|---|---|---|---|---|
| R1 | El modelo lee mal una fecha de vencimiento y se guarda (vehículo circula sin documentos, sin alerta) | Media | Muy alto | **CRÍTICO** | Validación de fecha ISO, `responseSchema`, patente con formato chileno | **`interrupt()` en el nodo `revision_humana` de `supervision.py`**, usado también por `subir`: nada se reemplaza sin `Command(resume=True)` |
| R2 | Inyección de prompt desde un documento del corpus | Baja | Alto | **ALTO** | `filtrar_inyeccion` + prompt v2 + contexto delimitado | Los descartes emiten `filtro_inyeccion` con nivel WARNING y el archivo; el encargado revisa ese evento y el corpus solo cambia por commit revisado |
| R3 | Respuesta legal incorrecta o desactualizada (el corpus no es normativa oficial) | Media | Alto | **ALTO** | Cada respuesta cita `[archivo.md]` para verificar; cada documento declara que es apoyo y que se confirme en fuentes oficiales | Revisión humana del corpus contra fuentes oficiales antes de cada cambio (commit); la cita permite al usuario comprobar |
| R4 | Dato personal o contenido sensible en los logs | Media | Alto | **ALTO** | `evento()` reduce textos largos a largo+huella; `redactar_pii` (correo, RUT, teléfono); la pregunta nunca se registra | Prueba `test_3_logs_sin_contenido_crudo` bloquea la entrega; muestreo humano de `logs/flotapp.jsonl` antes de compartirlo |
| R5 | Filtración de `GEMINI_API_KEY` | Baja | Alto | **ALTO** | Llave en `.env` (ignorado por git) y enviada en header `x-goog-api-key`, no en la URL del servicio RAG | Antes de entregar: `git check-ignore .env` y revisar `git status`. Toda la app (`miniapp.py`, `consumir_gemini.py` y el servicio RAG) envía la llave en header; ninguna URL la contiene |
| R6 | Alucinación cuando no hay contexto que respalde la pregunta | Media | Medio | MEDIO | Umbral de relevancia + frase de rechazo fija; 3/3 preguntas fuera de corpus rechazadas | — (medido en `docs/gate2-evaluacion.md`) |
| R7 | Costo o consumo descontrolado | Baja | Medio | MEDIO | `logs/consumo.jsonl` con tokens y costo por consulta; reintentos limitados a 3 | Revisión del consumo acumulado |
| R8 | La API no responde (503/429) | Alta | Bajo | MEDIO | Reintento con espera creciente; error controlado al usuario, sin traza | — |
| R9 | Índice desactualizado respecto del corpus | Media | Medio | MEDIO | Sincronización incremental por sha256 en cada arranque | — |

Los riesgos ALTO y CRÍTICO (R1 a R5) tienen un punto de supervisión humano nombrado. Solo R1 está implementado como pausa automática con `interrupt()`; R2 a R5 dependen de una revisión humana de proceso apoyada por eventos y pruebas, no de una pausa en el código.
