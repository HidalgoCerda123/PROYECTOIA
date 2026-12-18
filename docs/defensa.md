# Defensa Gate 3 — FLOTAPP (guion de 8 minutos)

Ritmo de referencia: 130 palabras por minuto. `python verificar_gate3.py` cuenta las palabras de cada bloque
hablado (los que tienen minutos en el título) y avisa si alguno se sale más de un 20 % de su objetivo.
Los ids (D-xx, LIM-xx, R-xx, PASO-x) existen en `docs/`; el verificador lo comprueba.

## Problema (1 min)

Quien tiene vehículos o conductores a cargo tiene que acordarse de siete documentos: permiso de circulación,
padrón, revisión técnica, SOAP, certificado de gases, seguro y licencia de conducir. Cada uno vence en una
fecha distinta y el problema llega cuando ya es tarde, en un control o al renovar el permiso. Hoy eso se lleva
en la cabeza o en una planilla que nadie actualiza. FLOTAPP lo resuelve: subo el PDF o una foto del
documento, la aplicación lee patente, tipo y vencimiento, yo reviso lo leído, y desde ahí me avisa por
correo a treinta, quince y un día. El usuario es una persona o una pyme con pocos vehículos; los requisitos
y criterios de aceptación están en la ficha.

## Arquitectura (2 min)

Son tres contenedores con docker compose. La API en FastAPI; una página web instalable en el celular, con un
proxy de la biblioteca estándar para no abrir CORS; y un proceso de recordatorios que usa la misma imagen y
revisa vencimientos cada pocas horas, sin repetir avisos (D-12). Los datos, los originales y las pausas viven
en un volumen y sobreviven a un reinicio.

Por dentro hay cuatro piezas. La primera lee el archivo con Gemini y un esquema JSON fijo; Python calcula los
estados y valida la patente, y nada se guarda hasta que una persona revisa el borrador y corrige si hace falta
(D-01, D-06 y D-11). Esas correcciones se cuentan: es la tasa de acierto real del modelo. Si la fecha no calza
con el calendario legal chileno, aparece una advertencia (D-13). La segunda es el RAG: un índice Chroma con
filtro de inyección y de datos personales antes del modelo, y una red de fundamentación después (D-02 y D-08).
La tercera es la supervisión: si un documento cambia una fecha ya registrada, la API responde 409 y un grafo
de LangGraph queda en pausa hasta que el dueño decide (D-04). La cuarta son los usuarios: claves con PBKDF2,
tokens que se pueden revocar y dos roles, dueño y encargado, con historial de quién hizo qué (D-16).

Sin llave todo funciona en modo simulado; en modo real sin llave la API responde 503 en vez de inventar (D-03).

## Riesgos (2 min)

Tengo catorce riesgos en la matriz y cada mitigación tiene pruebas que se ejecutan y pasan. Les cuento los
cinco que más pesan.

El más grave es que el modelo lea mal una fecha: el vehículo circularía vencido sin alerta (R-01). Lo mitigan
dos controles humanos: la revisión del borrador antes de guardar y la aprobación del dueño para cambiar una
fecha. Lo que queda es que alguien confirme sin mirar; por eso mido cuántas lecturas se corrigen (LIM-05).

Segundo, que el modelo invente una patente (R-02). Lo encontré al correr los casos contra Gemini real: con un
PDF ilegible devolvió "NULL" y se guardaba. Lo corregí y agregué una prueba que fallaba antes del arreglo.

Tercero, acceso no autorizado (R-11): todo exige sesión, cinco claves malas bloquean y cerrar sesión invalida
el token. Queda que no hay HTTPS propio, así que no se expone a internet sin un proxy (LIM-07).

Cuarto, que un recordatorio no llegue (R-13): si el correo falla, el aviso no se marca como enviado y se
reintenta. Queda que nadie avisa si el proceso se detiene (LIM-11).

Quinto, inyección y alucinación (R-03 y R-04): los filtros detienen lo conocido, pero una inyección
parafraseada o una afirmación falsa sin cifras pasan (LIM-02, LIM-03). Las llaves nunca entran al repositorio
ni a la imagen (R-06).

## Demo (2 min)

En vivo con `docker compose up -d --build --wait`; respaldo en [demo_respaldo.md](demo_respaldo.md)
(`python ensayo_demo.py` ensaya los 7 pasos, todos cumplen).

1. **PASO-1** — `/salud`; sin sesión la flota da 401; entro con usuario y clave.
2. **PASO-2** — pregunta por el SOAP: respuesta con `[soap.md]`.
3. **PASO-3** — subo una foto de una revisión técnica: queda en borrador, la confirmo; aparece en recordatorios y en el `.ics`; subo un SOAP con otra fecha: 409, el encargado no puede decidir (403), el dueño rechaza y la fecha se mantiene.
4. **PASO-4** — patente sin documentos: 404 con `{codigo, mensaje}`; entrada mal formada: 422, mismo formato.
5. **PASO-5** — ataque de inyección: rechazado sin llamar al modelo.
6. **PASO-6** — limitación a la vista: en simulado, "¿cuándo vence el permiso?" responde otra cosa (LIM-04).
7. **PASO-7** — modo real sin llave: 503 `modelo_no_disponible`; el resumen y los recordatorios siguen funcionando.

## Cierre (1 min)

Qué funciona: subir un PDF o una foto, revisar lo leído, recibir avisos, exportar al calendario, controlar la
mantención, preguntar con fuente y aprobar cambios de fecha, con usuarios y roles, por API, web y Docker.
Qué lo respalda: doscientas diez pruebas automáticas, cuarenta casos HTTP, una matriz de diecisiete escenarios
y catorce riesgos con evidencia. Qué no hace todavía: no detecta inyecciones parafraseadas, no tiene HTTPS
propio, los originales se guardan sin cifrar y el calendario legal es solo de vehículos particulares. Si
siguiera, lo primero sería resaltar en la revisión los campos donde el modelo dudó, porque la confirmación
humana es hoy el control más importante, y después medir la lectura con documentos de usuarios reales.
Gracias; quedo atento a sus preguntas.

## Preguntas probables (respuestas cortas, no se leen)

- **¿Por qué RAG y no fine-tuning?** Cita la fuente, no hay que reentrenar si cambia la norma y es barato (D-02, `docs/gate2-personalizacion.md`).
- **¿Qué pasa si Gemini cae?** Reintenta 3 veces y responde 503; el resumen guardado no usa el modelo (LIM-08, R-09).
- **¿Cuánto cuesta?** Unos US$ 0,28 cada 1.000 consultas con `gemini-3.5-flash-lite` (`docs/gate2-evaluacion.md`).
- **¿Cómo sé que la cita es correcta?** La red de fundamentación exige que la fuente esté entre las recuperadas y que cada fecha o cifra aparezca en ellas (R-04).
- **¿Qué tan buena es la recuperación?** Precisión 0,76 y exhaustividad 1,00 con Gemini, sobre preguntas mías (LIM-01).
- **¿Por qué un 409 y no aplicar el cambio?** Porque reemplazar una fecha correcta por una mala lectura es el riesgo más grave (R-01, D-04).
- **¿Por qué correo y no Telegram o WhatsApp?** Todo el mundo tiene correo y deja registro; Telegram obligaba a crear un bot. Llega un solo correo por envío, no uno por aviso; si el correo no está configurado queda la bandeja (D-12).
- **¿Por qué no guardan el RUT de la licencia?** No hace falta para avisar y es un dato personal (D-15, R-14).
- **¿Cómo entra alguien que descarga la app?** La primera vez la página pide crear la cuenta del dueño; solo funciona mientras no hay usuarios, después responde 409. No hay registro abierto (D-20, R-11).
- **¿Y si reinician el servidor?** Se cierran las sesiones (están en memoria) y hay que volver a entrar; los datos y las pausas siguen (LIM-07).
