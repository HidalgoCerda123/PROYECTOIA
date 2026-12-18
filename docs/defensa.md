# Defensa Gate 3 — FLOTAPP (guion de 8 minutos)

Ritmo de referencia: 130 palabras por minuto. `python verificar_gate3.py` cuenta las palabras de cada bloque
hablado (los que tienen minutos en el título) y avisa si alguno se sale más de un 20 % de su objetivo.
Los ids (D-xx, LIM-xx, R-xx, PASO-x) existen en `docs/`; el verificador lo comprueba.

## Problema (1 min)

Quien tiene uno o varios vehículos tiene que acordarse de cuatro documentos: permiso de circulación, padrón,
revisión técnica y SOAP. Cada uno vence en una fecha distinta y la multa o el problema llegan cuando ya es
tarde, por ejemplo en un control o al renovar el permiso, que exige los otros al día. Hoy eso se lleva en la
cabeza o en una planilla que nadie actualiza. FLOTAPP resuelve eso: subo el PDF de cada documento una sola
vez, la aplicación lee la patente, el tipo y la fecha de vencimiento, y me muestra por patente qué está
vigente, qué vence en los próximos treinta días y qué ya venció. Además puedo preguntar cómo funciona cada
trámite y la respuesta me dice de qué documento sale. El usuario es una persona o una pyme con pocos
vehículos; los requisitos y criterios de aceptación están en la ficha.

## Arquitectura (2 min)

Son dos contenedores levantados con docker compose. El primero es la API en FastAPI, con siete rutas: salud,
subir documento, ver una patente, resumen de la flota, consultas, y ver o decidir una aprobación. El segundo
es una página web mínima con un proxy de la biblioteca estándar, así el navegador nunca habla directo con la
API y no hace falta abrir CORS. Los datos y las pausas de aprobación viven en un volumen, por eso sobreviven
a un reinicio.

Por dentro hay tres piezas. La primera lee el PDF con Gemini y un esquema JSON fijo; el estado de cada
documento lo calcula Python, no el modelo, y la patente que devuelve el modelo se valida antes de guardarla
(D-01 y D-06). La segunda es el servicio RAG: un índice Chroma sobre siete textos propios, con filtro de
inyección y de datos personales antes del modelo, y una red de fundamentación después, que bloquea fuentes,
fechas o cifras que no estén en lo recuperado (D-02 y D-08). La tercera es la supervisión: si un PDF cambia
una fecha ya registrada, la API responde 409 y un grafo de LangGraph queda en pausa en SQLite hasta que una
persona aprueba o rechaza (D-04).

Dos decisiones más: sin llave todo funciona en modo simulado, que es como arranca compose, y en modo real
sin llave la API responde 503 en vez de inventar (D-03). Y todos los errores tienen el mismo formato, código
y mensaje, con un identificador de traza en cada respuesta (D-05).

## Riesgos (2 min)

Tengo diez riesgos en la matriz, y cada mitigación tiene pruebas que se ejecutan: cuarenta y una en total,
todas pasan. Les cuento los cuatro que más pesan.

El más grave es que el modelo lea mal una fecha y reemplace una correcta: el vehículo circularía con un
documento vencido sin alerta (R-01). La mitigación es la aprobación humana que mostraré en la demo. Lo que
queda es que el primer registro no pide aprobación: eso está declarado como LIM-05.

Segundo, que el modelo invente una patente (R-02). Esto no lo supuse: lo encontré al correr los casos contra
Gemini real. Con un PDF ilegible devolvió la patente "NULL" y la API la guardó. Lo corregí, agregué una
prueba que fallaba antes del arreglo, y dejé declarado que una patente inventada con formato válido no se
detecta.

Tercero, la inyección de prompt (R-03). El filtro por patrones detiene las conocidas antes del modelo, pero
una inyección parafraseada pasa; tengo una prueba que lo demuestra (LIM-02).

Cuarto, la alucinación (R-04). La red de fundamentación detiene fuentes y cifras inventadas, pero no una
afirmación falsa sin números (LIM-03).

La llave nunca entra al repositorio ni a la imagen: un buscador de secretos y la verificación del stack lo
comprueban en cada entrega (R-06).

## Demo (2 min)

En vivo con `docker compose up -d --build --wait`; respaldo en [demo_respaldo.md](demo_respaldo.md)
(`python ensayo_demo.py` ensaya los 7 pasos, todos cumplen).

1. **PASO-1** — `/salud`: servicio vivo y modelo activo.
2. **PASO-2** — pregunta por el SOAP: respuesta con `[soap.md]`.
3. **PASO-3** — estado de ABCD12 (vigente, vencido, sin vencimiento); subo un PDF nuevo (201); subo uno que cambia la fecha: 409, lo rechazo y la fecha se mantiene.
4. **PASO-4** — patente sin documentos: 404 con `{codigo, mensaje}`; entrada mal formada: 422, mismo formato.
5. **PASO-5** — ataque de inyección: rechazado sin llamar al modelo.
6. **PASO-6** — limitación a la vista: en simulado, "¿cuándo vence el permiso?" responde otra cosa (LIM-04).
7. **PASO-7** — modo real sin llave: 503 `modelo_no_disponible`; el resumen sigue funcionando.

## Cierre (1 min)

Qué funciona: subir un PDF y ver el estado, preguntar con fuente, aprobar cambios de fecha, todo por API,
web y Docker, con errores claros y sin secretos en el código. Qué lo respalda: más de cien pruebas
automáticas, veintiún casos HTTP, una matriz de diez escenarios y diez riesgos con evidencia, corridos también
contra Gemini real. Qué no hace todavía: no detecta inyecciones parafraseadas ni afirmaciones falsas sin
cifras, el primer registro no pide aprobación y es para un solo usuario, sin login. Si siguiera, lo primero
sería pedir confirmación también del primer registro, porque es el riesgo más alto que queda, y medir la
recuperación con preguntas de usuarios reales. Gracias; quedo atento a sus preguntas.

## Preguntas probables (respuestas cortas, no se leen)

- **¿Por qué RAG y no fine-tuning?** Cita la fuente, no hay que reentrenar si cambia la norma y es barato (D-02, `docs/gate2-personalizacion.md`).
- **¿Qué pasa si Gemini cae?** Reintenta 3 veces y responde 503; el resumen guardado no usa el modelo (LIM-08, R-09).
- **¿Cuánto cuesta?** Unos US$ 0,28 cada 1.000 consultas con `gemini-3.5-flash-lite` (`docs/gate2-evaluacion.md`).
- **¿Cómo sé que la cita es correcta?** La red de fundamentación exige que la fuente esté entre las recuperadas y que cada fecha o cifra aparezca en ellas (R-04).
- **¿Qué tan buena es la recuperación?** Precisión 0,76 y exhaustividad 1,00 con Gemini, sobre preguntas mías (LIM-01).
- **¿Por qué un 409 y no aplicar el cambio?** Porque reemplazar una fecha correcta por una mala lectura es el riesgo más grave (R-01, D-04).
