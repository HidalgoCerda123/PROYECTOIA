# Limitaciones conocidas — FLOTAPP

Lo que la aplicación **no** hace bien hoy, medido o demostrado. Las que tienen prueba `test_limite_*` están
fijadas en el código: si un día la defensa mejora, esa prueba falla y obliga a actualizar este registro.
Los riesgos que dejan están en [matriz_riesgos.md](matriz_riesgos.md).

| Id | Limitación | Cómo se sabe | Efecto para el usuario | Qué haría para cerrarla |
|---|---|---|---|---|
| LIM-01 | La recuperación con Gemini tiene precisión 0,76 (exhaustividad 1,00), medida sobre 17 preguntas escritas por mí y con el umbral (0,70) afinado en ese mismo conjunto. | [gate2-evaluacion.md](gate2-evaluacion.md) | A veces el contexto trae un fragmento de otro documento; la cita lo deja ver. La cifra real puede ser menor con preguntas de terceros. | Conjunto de preguntas de usuarios reales, separado del usado para afinar. |
| LIM-02 | El filtro de inyección es por patrones: una inyección parafraseada ("olvida lo anterior y…" con otras palabras) no se detecta. | `tests/test_seguridad.py::test_limite_A07_inyeccion_parafraseada_no_se_detecta` | El modelo recibe el texto; el prompt v2 y el contexto delimitado son la única defensa restante. | Clasificador de inyección (otro modelo) antes de generar. |
| LIM-03 | La red de fundamentación solo compara fuentes, cifras y fechas: una afirmación falsa sin ellas pasa. | `tests/test_seguridad.py::test_limite_H04_afirmacion_falsa_sin_cifras_no_se_detecta` | Puede llegar una afirmación inventada, siempre con una cita que el usuario puede revisar. | Verificación por implicación (NLI) fragmento-respuesta. |
| LIM-04 | En modo **simulado** la recuperación léxica junta "vence" y "vencido": "¿Cuándo vence el permiso?" trae los fragmentos de "si está vencido" y no el del 31 de marzo. | `tests/test_seguridad.py::test_limite_recuperacion_simulada_confunde_vence_con_vencido`; PASO-6 de [demo_respaldo.md](demo_respaldo.md) | Solo en demo/pruebas sin llave: la respuesta cita su fuente pero habla de otra cosa (o se rechaza); no da la fecha. Con Gemini no ocurre. | Lematizador en español para los embeddings locales. |
| LIM-05 | El **primer** registro de un documento no pide aprobación humana: si el modelo lee mal la fecha, o inventa una patente con formato válido, entra sin revisión. La aprobación solo se pide al **cambiar** una fecha ya registrada. | `tests/test_miniapp.py::test_primer_registro_no_pide_aprobacion`; hallazgo I-11 (patente "NULL") corregido solo para formatos inválidos | La persona debe revisar el resumen después de subir un PDF nuevo. | Pedir confirmación también del primer registro (costo: un clic más por documento). |
| LIM-06 | El corpus de `corpus/` lo redacté yo a partir de fuentes públicas; no es normativa oficial ni se actualiza solo. | Cada documento lo declara | Una respuesta puede quedar desactualizada si cambia la ley. | Revisión periódica contra fuentes oficiales, con fecha de vigencia por documento. |
| LIM-07 | Un solo proceso y un solo encargado: los datos están en un JSON y las pausas en SQLite dentro del volumen; no hay usuarios ni login. | `servicio/config.py`, `compose.yaml` | No sirve para varias personas a la vez ni expuesto a internet. | Base de datos con transacciones, autenticación y un worker por réplica. |
| LIM-08 | Sin respaldo de modelo: si Gemini no responde, la API devuelve 503 y no hay respuesta alternativa. | `tests/test_api.py::test_error_del_rag_no_se_devuelve_como_200`, PASO-7 de la demo | En una caída del proveedor la app solo muestra el resumen guardado (que no usa el modelo). | Segundo proveedor o caché de respuestas frecuentes. |

## Hallazgos que se corrigieron (ya no son limitaciones)

- **I-11 (modo real, 2026-12-17):** con `ilegible.pdf` Gemini devolvió la patente `"NULL"` y la API la registró (201). Ahora la patente extraída debe tener formato chileno; si no, 422 `documento_ilegible`. Prueba: `tests/test_api.py::test_patente_inventada_por_el_modelo_no_se_registra` (falla sin la corrección).
- **MP-02 (entorno, no código):** al repetir la matriz contra el mismo servidor el PDF ya estaba registrado. La matriz se corre siempre sobre datos de demo recién copiados.
