# Gate 3 — autoevaluación con evidencia

Generado por `python verificar_gate3.py --con-docker`; no se edita a mano. Puntaje = peso × (comprobaciones que pasan / comprobaciones del criterio). Es una autoevaluación de la evidencia: la demo y la defensa se evalúan en vivo.

- Fecha: 2026-12-18T18:09 · Commit: b763bf0
- **Puntaje: 100.0 / 100** (umbral 60) · nota estimada **7.0**
- No compensables (propuesta): 7 de 7 cumplen
- Resultado: **APRUEBA** según esta autoevaluación

## Criterios

| Criterio | Peso | Puntaje | Comprobaciones |
|---|---|---|---|
| C1 Problema, requerimientos y arquitectura | 10 | 10.0 | ficha ✔, arquitectura ✔, decisiones ✔ |
| C2 Funcionamiento de punta a punta | 25 | 25.0 | pruebas_api ✔, pruebas_funciones ✔, registro_casos ✔, matriz ✔, demo ✔, stack ✔ |
| C3 Integración de IA, orquestación y RAG | 15 | 15.0 | pruebas_rag ✔, pruebas_seguridad ✔, corrida_real ✔ |
| C4 Backend FastAPI y Docker | 15 | 15.0 | dockerfile_api ✔, dockerfile_interfaz ✔, compose ✔, stack ✔ |
| C5 QA y pruebas | 10 | 10.0 | pytest ✔, matriz ✔, registro_casos ✔ |
| C6 Seguridad, riesgos y trazabilidad | 10 | 10.0 | riesgos ✔, secretos ✔, pruebas_seguridad ✔, trazabilidad ✔ |
| C7 Documentación técnica | 5 | 5.0 | readme ✔, limitaciones ✔, frio ✔ |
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
| NC-7 | Los datos de la flota solo se ven con sesión y según el rol | cumple |

## Detalle de cada comprobación

| Comprobación | Estado | Salida |
|---|---|---|
| arquitectura | cumple | docs/desicion-arquitectura.md + diagrama |
| compose | cumple | api + interfaz + recordatorios, healthcheck y depends_on healthy, secretos solo por entorno |
| corrida_real | cumple | casos y matriz registrados contra Gemini real |
| decisiones | cumple | 20 decisiones |
| defensa | cumple | Problema 121/130 palabras, Arquitectura 251/260 palabras, Riesgos 230/260 palabras, Cierre 124/130 palabras, casos 40=40, escenarios 17=17, pruebas 210=210, riesgos 14=14, demo 7 pasos = ensayo_demo.py |
| demo | cumple | 7 de 7 pasos cumplen; 6.5 s con arranque de servidores (presupuesto de la demo 120 s) |
| dockerfile_api | cumple | Dockerfile: 7 de 7 reglas cumplidas |
| dockerfile_interfaz | cumple | interfaz/Dockerfile: 7 de 7 reglas cumplidas |
| entregables | cumple | 28 archivos |
| ficha | cumple | RF y CA en docs/ficha.md |
| frio | cumple | Prueba en frío: 5 de 5 pasos cumplidos |
| limitaciones | cumple | 12 limitaciones |
| matriz | cumple | 17 de 17 escenarios cumplen lo esperado |
| pruebas_api | cumple | 21/21 pruebas de test_api.py |
| pruebas_funciones | cumple | 25/25 pruebas de test_funciones.py |
| pruebas_rag | cumple | 15/15 pruebas de test_rag.py, 4/4 pruebas de test_gate2.py |
| pruebas_seguridad | cumple | 18/18 pruebas de test_seguridad.py |
| pytest | cumple | 210 passed in 28.25s |
| readme | cumple | README: OK |
| registro_casos | cumple | **PASA** (40/40 casos) |
| respaldo | cumple | docs/demo_respaldo.md con los 7 pasos |
| riesgos | cumple | 14 riesgos; reglas: OK; evidencia: 104 passed in 17.27s |
| secretos | cumple | 99 archivos revisados, 0 posibles secretos |
| stack | cumple | 7 de 7 comprobaciones del stack cumplidas |
| trazabilidad | cumple | trace_id en respuesta, logs y consumo |

## Pendiente (no automatizable)

- Ensayo hablado del guion de [defensa.md](defensa.md) con cronómetro, apoyado en [presentacion_gate3.pptx](presentacion_gate3.pptx) (7 diapositivas).
- Verificación cruzada / prueba de transferencia con otra persona siguiendo el README desde cero (`probar_en_frio.py` lo automatiza con Docker, pero no reemplaza a una persona).
- Contrastar los no compensables con la rúbrica oficial del curso.
