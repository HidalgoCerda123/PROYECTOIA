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
- **Costo:** solo el dueño decide; si no está, el cambio espera. El primer registro se revisa en el borrador (D-11).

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
- **Costo:** JS en línea (`unsafe-inline`, LIM-12); sin build ni componentes reutilizables.

### D-10 — Imagen `python:3.14-slim`, dependencias fijadas y usuario sin privilegios
- **Elegido:** la misma versión de Python del desarrollo; `requirements.txt` (directas) + `constraints.txt` (todas fijadas); dependencias antes del código para aprovechar la caché; usuario uid 10001; `HEALTHCHECK /salud`; la llave solo por entorno.
- **Descartado:** `python:3.11-slim`: el freeze del desarrollo no se probó en esa versión.
- **Costo:** imagen grande (≈930 MB) por `chromadb`/`onnxruntime`.

### D-11 — Borrador revisado antes de guardar
- **Elegido:** `POST /documentos` devuelve **202** con lo que leyó el modelo; nada se registra hasta `POST /borradores/{id}/confirmar`, donde la persona corrige tipo, patente (o titular) o fecha. Cada corrección queda en `/metricas/lectura` (tasa de acierto real del modelo).
- **Descartado:** registrar directo (lo que había: LIM-05) y pedir aprobación del dueño para todo (demasiada fricción).
- **Costo:** un clic más por documento; la revisión puede hacerse sin mirar (LIM-05).

### D-12 — Recordatorios en un proceso aparte, con avisos que no se repiten
- **Elegido:** servicio `recordatorios` en compose (misma imagen) que cada N horas calcula umbrales 30/15/1 días y vencido, más un resumen los lunes; cada aviso tiene una clave en `avisos.json` y no se reenvía. Los avisos llegan **por correo** (SMTP de la biblioteca estándar, STARTTLS o SSL), todos juntos en un mensaje por ejecución; mientras el correo no esté configurado quedan en una bandeja visible en la interfaz.
- **Descartado:** un hilo dentro de la API (se duplica con varios workers y muere con ella) y Telegram (se usó primero y se cambió: obliga a crear un bot y a que cada persona lo use; el correo ya lo tiene todo el mundo y deja registro). Un correo por aviso (llenaría la bandeja de entrada).
- **Costo:** un contenedor más y nadie avisa si se cae (LIM-11); hay que guardar la clave de una cuenta de correo (en Gmail, una contraseña de aplicación) y el aviso puede caer en spam.

### D-13 — Calendario legal como advertencia y exportación .ics
- **Elegido:** si la fecha no calza con el calendario chileno (31 de marzo; revisión técnica por último dígito) se muestra una advertencia en la revisión y se sugieren fechas; `/calendario.ics` exporta los vencimientos con alarmas a 30 y 1 día para cualquier calendario.
- **Descartado:** rechazar fechas fuera de calendario (hay excepciones legítimas) y sincronizar con Google Calendar (OAuth, datos a un tercero).
- **Costo:** solo vehículos particulares (LIM-09); el .ics es una foto del momento, no se actualiza solo.

### D-14 — Originales guardados por huella y fotos aceptadas
- **Elegido:** el PDF o la foto (JPG/PNG, firma comprobada contra la extensión) se guarda como `archivos/<sha256>.<ext>`; el nombre del usuario nunca toca el disco. La misma huella evita leer dos veces el mismo archivo.
- **Descartado:** guardar con el nombre original (rutas con `..`) y convertir fotos a PDF.
- **Costo:** originales sin cifrar (LIM-10).

### D-15 — Licencias de conducir por titular, sin RUT
- **Elegido:** la licencia se registra por nombre del titular (no tiene patente); el prompt pide solo el nombre y nunca el RUT.
- **Descartado:** asociar licencia a una patente (un conductor maneja varios vehículos) y guardar el RUT (dato personal innecesario).
- **Costo:** dos personas con el mismo nombre se confunden.

### D-16 — Usuarios propios con PBKDF2, tokens en memoria y dos roles
- **Elegido:** claves PBKDF2-SHA256 (200 000 iteraciones, sal por usuario); token aleatorio guardado solo como huella SHA-256 y con vencimiento; 5 fallos en 5 minutos → 429; roles **dueño** (aprueba, envía avisos, crea usuarios, ve historial) y **encargado** (sube y revisa). El primer dueño sale de `FLOTAPP_ADMIN_CLAVE`.
- **Descartado:** OAuth/Google (cuenta externa y red para entrar) y JWT (no se puede revocar sin lista negra).
- **Costo:** reiniciar cierra las sesiones y no hay TLS propio (LIM-07).

### D-17 — Solo vencimientos: sin control de gastos y sin documentos que no vencen en el resumen
- **Elegido:** FLOTAPP se limita a que ningún documento venza sin aviso. El resumen muestra solo lo que vence (vigente, por vencer, vencido); el padrón se guarda y se puede consultar por API, pero no ocupa espacio en la vista.
- **Descartado:** un control de costos con proyección anual (se probó y se quitó: obligaba a escribir montos a mano, no tiene que ver con registrar documentos y la proyección solo era tan buena como esos montos) y un contador de documentos "sin vencimiento" (no pide ninguna acción).
- **Costo:** quien quiera saber cuánto gasta en la flota necesita otra herramienta.

### D-18 — El asistente responde sobre la flota propia con un fragmento generado
- **Elegido:** si la pregunta es sobre los datos del usuario (posesivos como "tengo" o "mi flota", una patente o el nombre de un conductor), se agrega al contexto un fragmento `mi_flota.md` armado en el momento con lo registrado, agrupado por estado y con cada fecha en dos formatos. Pasa por el mismo filtro de inyección y la misma red de fundamentación que el corpus, y la respuesta lo cita ("Tu flota" en la página). Prompt `rag-respuesta` v3.
- **Descartado:** indexar los datos de la flota en Chroma (quedarían desactualizados apenas se registra algo) y dejar que el modelo consulte la API con herramientas (más llamadas, más superficie de ataque).
- **Costo:** la detección de "pregunta propia" es por palabras: "¿cuándo vence el padrón?" se responde con la norma, no con los datos; y en modo real los datos de la flota se envían a Gemini cuando la pregunta es sobre ella (R-14).

### D-19 — Subida en masa sin saltarse la revisión
- **Elegido:** `POST /documentos/lote` recibe hasta 20 archivos y pasa cada uno por el mismo `subir_documento` de siempre: el modelo lee la patente (o el titular de la licencia), con eso se agrupa por vehículo y cada documento queda como borrador. Un archivo ilegible no detiene a los demás; si el modelo deja de responder, los que faltan se informan sin intentarlo. En la página, "Revisar uno por uno" abre los borradores seguidos, ordenados por vehículo.
- **Descartado:** confirmar todo el lote de una vez (rompería D-11: una patente mal leída quedaría registrada en otro vehículo sin que nadie la mire) y leer los archivos en paralelo (agota la cuota de Gemini y complica el orden de los avisos de error).
- **Costo:** 20 documentos son 20 lecturas del modelo en una sola petición (puede tardar más de un minuto en modo real; la página los manda en tandas para mostrar el avance) y la persona igual revisa cada uno.

### D-20 — Primer uso: crear el dueño desde la página, una sola vez
- **Elegido:** si la API no tiene ningún usuario (y no se definió `FLOTAPP_ADMIN_CLAVE`), la página muestra *Crea la cuenta del dueño* y `POST /configuracion-inicial` crea ese dueño y abre su sesión. Se comprueba "no hay usuarios" dentro del mismo cerrojo que escribe `usuarios.json`, así dos primeros usos simultáneos no crean dos dueños. Apenas existe un usuario responde 409 `ya_configurado`; los encargados los sigue creando el dueño (D-16). Así quien descarga la app (por ejemplo, quien revisa la entrega) puede usarla sin editar archivos.
- **Descartado:** registro abierto (cualquiera que llegue a la página vería la flota; rompe R-11 y NC-7) y una clave de demostración fija en el repositorio o en `compose.yaml` (sería un secreto público, R-06).
- **Costo:** en una instalación nueva, quien abra primero la página se queda con la cuenta del dueño. Para uso real se recomienda crear el dueño apenas se levanta, o definir `FLOTAPP_ADMIN_CLAVE` antes de arrancar (R-11).
