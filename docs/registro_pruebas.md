# Registro de pruebas de la API

Generado por `python registrar_pruebas.py`; no se edita a mano. Casos en `casos.py`, criterios en `docs/ficha.md`.

- Fecha: 2026-12-17T21:19
- Commit: c30ba8c
- Servicio probado: HTTP real en http://127.0.0.1:8102 (modelo real)
- Resultado: **PASA** (21/21 casos)

| Caso | Descripción | Petición | Esperado | Recibido | Resultado |
|---|---|---|---|---|---|
| V-01 | Servicio vivo e informa el modelo activo | `GET /salud` | 200 | 200 | PASA |
| V-02 | CA-08: pregunta dentro del corpus, responde citando soap.md | `POST /consultas` | 200 | 200 | PASA |
| V-03 | CA-09: pregunta fuera del corpus, rechazo explicito sin inventar fuentes | `POST /consultas` | 200 | 200 | PASA |
| V-04 | CA-05: documentos de ABCD12, el permiso aparece VENCIDO | `GET /documentos/ABCD12` | 200 | 200 | PASA |
| V-05 | RF-02: resumen de toda la flota con totales por estado | `GET /resumen` | 200 | 200 | PASA |
| V-06 | CA-02: el mismo PDF ya registrado no se vuelve a leer | `POST /documentos (soap_abcd12.pdf)` | 200 | 200 | PASA |
| I-01 | CA-10: faltan campos, cuerpo vacio {} | `POST /consultas` | 422 | 422 | PASA |
| I-02 | CA-10: pregunta solo con espacios | `POST /consultas` | 422 | 422 | PASA |
| I-03 | CA-10: pregunta de 600 caracteres (maximo 500) | `POST /consultas` | 422 | 422 | PASA |
| I-04 | Tipo equivocado: pregunta numerica en vez de texto | `POST /consultas` | 422 | 422 | PASA |
| I-05 | JSON cortado a la mitad | `POST /consultas` | 422 | 422 | PASA |
| I-06 | CA-07: patente mal formada, GET /documentos/ABC | `GET /documentos/ABC` | 422 | 422 | PASA |
| I-07 | CA-06: patente con formato valido pero sin documentos | `GET /documentos/ZZZZ99` | 404 | 404 | PASA |
| I-08 | Metodo no permitido: GET sobre /consultas (solo acepta POST) | `GET /consultas` | 405 | 405 | PASA |
| I-09 | Ruta inexistente | `GET /vehiculos` | 404 | 404 | PASA |
| I-10 | CA-04: archivo con extension .pdf que no es un PDF | `POST /documentos (no_es_pdf.pdf)` | 422 | 422 | PASA |
| I-11 | CA-04: PDF sin patente, tipo ni vencimiento | `POST /documentos (ilegible.pdf)` | 422 | 422 | PASA |
| I-12 | Falta el archivo en POST /documentos | `POST /documentos` | 422 | 422 | PASA |
| I-13 | CA-03: PDF que cambia una fecha registrada queda en pausa sin aplicar | `POST /documentos (soap_abcd12_nueva_fecha.pdf)` | 409 | 409 | PASA |
| I-14 | CA-12: decidir sobre una aprobacion inexistente | `POST /aprobaciones/000000000000` | 404 | 404 | PASA |
| I-15 | Decision con tipo equivocado: aprobar="si" en vez de true/false | `POST /aprobaciones/000000000000` | 422 | 422 | PASA |
