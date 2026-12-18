# Gate 3 — autoevaluación con evidencia

Generado por `python verificar_gate3.py --con-docker`; no se edita a mano. Puntaje = peso × (comprobaciones que pasan / comprobaciones del criterio). Es una autoevaluación de la evidencia: la demo y la defensa se evalúan en vivo.

- Fecha: 2026-12-17T21:29 · Commit: c30ba8c (con cambios sin commitear)
- **Puntaje: 100.0 / 100** (umbral 60) · nota estimada **7.0**
- No compensables (propuesta): 6 de 6 cumplen
- Resultado: **APRUEBA** según esta autoevaluación

## Criterios

| Criterio | Peso | Puntaje | Comprobaciones |
|---|---|---|---|
| C1 Problema, requerimientos y arquitectura | 10 | 10.0 | ficha ✔, arquitectura ✔, decisiones ✔ |
| C2 Funcionamiento de punta a punta | 25 | 25.0 | pruebas_api ✔, registro_casos ✔, matriz ✔, demo ✔, stack ✔ |
| C3 Integración de IA, orquestación y RAG | 15 | 15.0 | pruebas_rag ✔, pruebas_seguridad ✔, corrida_real ✔ |
| C4 Backend FastAPI y Docker | 15 | 15.0 | dockerfile_api ✔, dockerfile_interfaz ✔, compose ✔, stack ✔ |
| C5 QA y pruebas | 10 | 10.0 | pytest ✔, matriz ✔, registro_casos ✔ |
| C6 Seguridad, riesgos y trazabilidad | 10 | 10.0 | riesgos ✔, secretos ✔, pruebas_seguridad ✔, trazabilidad ✔ |
| C7 Documentación técnica | 5 | 5.0 | readme ✔, limitaciones ✔ |
| C8 Demo y defensa | 10 | 10.0 | demo ✔, respaldo ✔, defensa ✔ |

## No compensables (propuestos)

Los oficiales viven en el `rubrica_gate3.py` del curso, que no está en este repositorio: contrastar antes de entregar.

| Id | Condición | Estado |
|---|---|---|
| NC-1 | La aplicación arranca con docker compose y /salud responde | cumple |
| NC-2 | Ningún secreto en el repositorio ni en la imagen | cumple |
| NC-3 | Sin excepciones no capturadas: los errores salen con formato común y el 500 es genérico | cumple |
| NC-4 | Las respuestas citan una fuente que existe | cumple |
| NC-5 | Supervisión humana real antes de cambiar una fecha | cumple |
| NC-6 | Logs sin el contenido de preguntas ni documentos | cumple |

## Detalle de cada comprobación

| Comprobación | Estado | Salida |
|---|---|---|
| arquitectura | cumple | docs/desicion-arquitectura.md + diagrama |
| compose | cumple | api + interfaz, healthcheck y depends_on healthy, llave solo por entorno |
| corrida_real | cumple | casos y matriz registrados contra Gemini real |
| decisiones | cumple | 10 decisiones |
| defensa | cumple | palabras Problema 148/130, Arquitectura 260/260, Riesgos 219/260, Cierre 118/130 |
| demo | cumple | 7 de 7 pasos cumplen; 5.1 s con arranque de servidores (presupuesto de la demo 120 s) |
| dockerfile_api | cumple | Dockerfile: 7 de 7 reglas cumplidas |
| dockerfile_interfaz | cumple | interfaz/Dockerfile: 7 de 7 reglas cumplidas |
| entregables | cumple | 17 archivos |
| ficha | cumple | RF y CA en docs/ficha.md |
| limitaciones | cumple | 8 limitaciones |
| matriz | cumple | 10 de 10 escenarios cumplen lo esperado |
| pruebas_api | cumple | 14/14 pruebas de test_api.py |
| pruebas_rag | cumple | 15/15 pruebas de test_rag.py, 4/4 pruebas de test_gate2.py |
| pruebas_seguridad | cumple | 12/12 pruebas de test_seguridad.py |
| pytest | cumple | 105 passed in 3.54s |
| readme | cumple | README: OK |
| registro_casos | cumple | **PASA** (21/21 casos) |
| respaldo | cumple | docs/demo_respaldo.md con los 7 pasos |
| riesgos | cumple | 10 riesgos; reglas: OK; evidencia: 41 passed in 2.75s |
| secretos | cumple | 78 archivos revisados, 0 posibles secretos |
| stack | cumple | 6 de 6 comprobaciones del stack cumplidas |
| trazabilidad | cumple | trace_id en respuesta, logs y consumo |

## Pendiente (no automatizable)

- Presentación ejecutiva (diapositivas) y ensayo hablado del guion de [defensa.md](defensa.md) con cronómetro.
- Verificación cruzada / prueba de transferencia con otra persona siguiendo el README desde cero.
- Contrastar los no compensables con la rúbrica oficial del curso.
