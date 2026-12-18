# Registro de pruebas de la API

Generado por `python registrar_pruebas.py`; no se edita a mano. Casos en `casos.py`, criterios en `docs/ficha.md`.

- Fecha: 2026-12-18T15:52
- Commit: 7794bb4
- Servicio probado: HTTP real en http://127.0.0.1:8102 (modelo real)
- Resultado: **PASA** (40/40 casos)

| Caso | Descripción | Petición | Esperado | Recibido | Resultado |
|---|---|---|---|---|---|
| V-01 | Servicio vivo e informa el modelo activo | `GET /salud` | 200 | 200 | PASA |
| V-02 | CA-08: pregunta dentro del corpus, responde citando soap.md | `POST /consultas` | 200 | 200 | PASA |
| V-03 | CA-09: pregunta fuera del corpus, rechazo explicito sin inventar fuentes | `POST /consultas` | 200 | 200 | PASA |
| V-04 | CA-05: documentos de ABCD12, el permiso aparece VENCIDO | `GET /documentos/ABCD12` | 200 | 200 | PASA |
| V-05 | RF-02: resumen de toda la flota con totales por estado | `GET /resumen` | 200 | 200 | PASA |
| V-06 | CA-02: el mismo PDF ya registrado no se vuelve a leer | `POST /documentos (soap_abcd12.pdf)` | 200 | 200 | PASA |
| V-07 | CA-16: un PDF leido queda como borrador pendiente, sin registrarse | `POST /documentos (permiso_efgh34.pdf)` | 202 | 202 | PASA |
| V-08 | CA-22: una foto PNG del documento tambien se lee | `POST /documentos (foto_revision_efgh34.png)` | 202 | 202 | PASA |
| V-09 | CA-23: una licencia de conducir se lee con su titular, sin patente | `POST /documentos (licencia_juan_perez.pdf)` | 202 | 202 | PASA |
| V-10 | CA-19: calendario .ics con los vencimientos futuros | `GET /calendario.ics` | 200 | 200 | PASA |
| V-11 | CA-20: fechas legales sugeridas para una patente (termina en 2 -> mayo) | `GET /vehiculos/ABCD12/sugerencias` | 200 | 200 | PASA |
| V-12 | CA-17: recordatorios pendientes incluyen el permiso vencido | `GET /recordatorios/pendientes` | 200 | 200 | PASA |
| V-13 | CA-18: tasa de acierto del modelo al leer | `GET /metricas/lectura` | 200 | 200 | PASA |
| V-14 | CA-24: la sesion dice el usuario y su rol | `GET /sesiones/actual` | 200 | 200 | PASA |
| V-15 | CA-25: el encargado puede consultar el resumen | `GET /resumen [encargado]` | 200 | 200 | PASA |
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
| I-13 | CA-16: confirmar un borrador que no existe | `POST /borradores/000000000000/confirmar` | 404 | 404 | PASA |
| I-14 | CA-12: decidir sobre una aprobacion inexistente | `POST /aprobaciones/000000000000` | 404 | 404 | PASA |
| I-15 | Decision con tipo equivocado: aprobar="si" en vez de true/false | `POST /aprobaciones/000000000000` | 422 | 422 | PASA |
| I-16 | CA-24: sin sesion no se ve la flota | `GET /resumen [sin sesion]` | 401 | 401 | PASA |
| I-17 | CA-24: token inventado | `GET /resumen [invalido]` | 401 | 401 | PASA |
| I-18 | CA-24: clave incorrecta al iniciar sesion | `POST /sesiones [sin sesion]` | 401 | 401 | PASA |
| I-19 | CA-25: el encargado no puede aprobar cambios de fecha | `POST /aprobaciones/000000000000 [encargado]` | 403 | 403 | PASA |
| I-20 | CA-25: el encargado no ve el historial | `GET /historial [encargado]` | 403 | 403 | PASA |
| I-21 | CA-27: mantencion con intervalo absurdo (cada 10 km) | `PUT /vehiculos/ABCD12/mantencion` | 422 | 422 | PASA |
| I-22 | CA-27: la ultima mantencion no puede tener mas km que el odometro | `PUT /vehiculos/ABCD12/mantencion` | 422 | 422 | PASA |
| I-23 | CA-24: crear usuario con clave corta | `POST /usuarios` | 422 | 422 | PASA |
| I-24 | CA-21: descargar el original de un documento que no se subio | `GET /documentos/ABCD12/archivo?tipo=Seguro%20automotriz` | 404 | 404 | PASA |
| I-25 | CA-18: confirmar con una fecha imposible (30 de febrero) | `POST /borradores/000000000000/confirmar` | 422 | 422 | PASA |
