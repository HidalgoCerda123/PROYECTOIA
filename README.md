# FLOTAPP

Aplicación que avisa cuándo vencen los documentos obligatorios de tus vehículos y conductores: Permiso de circulación, Padrón, Revisión técnica, SOAP, Certificado de gases, Seguro automotriz y Licencia de conducir. Subes cada PDF **o una foto tomada con el celular**; **Gemini** lo lee y extrae patente (o titular, en la licencia), tipo y fecha de vencimiento; **tú revisas y corriges** lo leído antes de guardarlo. FLOTAPP muestra el estado de cada documento que vence (`VIGENTE`, `POR VENCER` a 30 días o menos, `VENCIDO`; el padrón, que no vence, se guarda pero no aparece en el resumen), **avisa por correo** a 30, 15 y 1 día antes de cada vencimiento, cuando algo vence, cuando una mantención se acerca y con un resumen los lunes, exporta los vencimientos a tu calendario (`.ics`), advierte si una fecha no calza con el calendario legal chileno, guarda el original para descargarlo, y controla la mantención por kilómetros. Responde preguntas sobre los trámites con un RAG que **cita la fuente** (`[soap.md]`) y no cambia una fecha ya registrada sin que el **dueño** lo apruebe. Hay usuarios con clave y dos roles (dueño y encargado) y un historial de quién hizo qué.

Se usa de tres formas: una **API HTTP** (FastAPI), una **página web instalable en el celular** (PWA) y la línea de comandos original (`src/miniapp.py`). Todo arranca con `docker compose up`.

Problema, usuarios y criterios de aceptación: [docs/ficha.md](docs/ficha.md). Arquitectura y elección de modelo: [docs/desicion-arquitectura.md](docs/desicion-arquitectura.md).

```
navegador/celular ──> interfaz (proxy, :8080) ──/api/*──> api FastAPI (:8000) ──> miniapp (lectura PDF/foto con Gemini)
                                                              │                 servicio_rag (Chroma + Gemini, citas)
                                                              │                 supervision (LangGraph, pausa humana)
recordatorios (cada N horas) ──> correo (o bandeja)           │
        └──────────────────── volumen flotapp-datos: flotapp.json, usuarios, borradores, originales, supervision.sqlite
```

## 1. Requisitos

- **Docker** con Compose v2 (`docker compose version`) para la forma recomendada.
- Para correr sin Docker o ejecutar las pruebas: **Python 3.14** (desarrollado con 3.14.8) y Git.
- **Opcional:** una llave de API de Gemini ([Google AI Studio](https://aistudio.google.com/apikey) → "Create API key"). Sin llave todo funciona en **modo simulado**.

## 2. Instalación

```powershell
git clone https://github.com/HidalgoCerda123/PROYECTOIA.git
cd PROYECTOIA
python -m venv venv
venv\Scripts\Activate.ps1                 # macOS/Linux: source venv/bin/activate
pip install -r requirements-dev.txt -c constraints.txt
```

`requirements.txt` tiene solo lo que necesita la API para ejecutarse; `requirements-dev.txt` le suma las herramientas de prueba; `constraints.txt` fija la versión exacta de todas las dependencias (también las indirectas). Con Docker no hace falta instalar nada de esto.

## 3. Configuración

```powershell
copy .env.example .env                    # macOS/Linux: cp .env.example .env
```

| Variable | Para qué | Por omisión |
|---|---|---|
| `GEMINI_API_KEY` | **Secreto.** Llave de Gemini. Solo va en `.env` (ignorado por git y por `.dockerignore`). | vacía |
| `FLOTAPP_ADMIN_CLAVE` | **Secreto, opcional.** Clave (10+ caracteres) del primer usuario dueño; se crea al arrancar si no hay usuarios. Después puedes borrarla del `.env`. | vacía: la página pide crear la cuenta del dueño la primera vez |
| `FLOTAPP_ADMIN_USUARIO` | Nombre de ese primer dueño. | `admin` |
| `SMTP_CLAVE` | **Secreto.** Clave de la cuenta que envía los avisos. En Gmail: activa la verificación en dos pasos y crea una *contraseña de aplicación*. | vacía |
| `SMTP_HOST` / `SMTP_PUERTO` / `SMTP_SEGURIDAD` | Servidor de correo (p. ej. `smtp.gmail.com`, 587, `starttls`; o 465 con `ssl`). Sin `SMTP_HOST` los avisos van a la bandeja de la página. | vacío / 587 / `starttls` |
| `SMTP_USUARIO` / `SMTP_REMITENTE` | Cuenta con la que se inicia sesión y dirección "De:" (si falta, se usa la cuenta). | vacíos |
| `AVISOS_CORREO_PARA` | Quién recibe los avisos, separados por coma. | vacío |
| `RECORDATORIOS_CADA_HORAS` | Cada cuánto revisa vencimientos el servicio `recordatorios`. | 6 |
| `FLOTAPP_MODO` | `simulado` (sin red: extractor, embeddings y modelo locales) o `real` (Gemini; sin llave responde 503). | `simulado` en Docker; fuera de Docker, `real` si hay llave |
| `API_PORT` / `UI_PORT` | Puertos publicados por compose (cámbialos si 8000/8080 están ocupados). | 8000 / 8080 |
| `FLOTAPP_DATOS` / `FLOTAPP_SUPERVISION` | Dónde se guardan los vehículos y las pausas de aprobación (usuarios, borradores, originales e historial van en la misma carpeta). | `data/flotapp.json`, `data/supervision.sqlite` |
| `FLOTAPP_SESION_HORAS` | Duración de una sesión. | 12 |

## 4. Cómo arrancar

**Con Docker (recomendado):**

```powershell
docker compose up -d --build --wait
```

Abre la interfaz en `http://localhost:8080`. **La primera vez** (sin usuarios) la página muestra *Crea la cuenta del dueño*: eliges usuario y clave (10+ caracteres) y entras; solo se puede hacer una vez, después es un login normal. Si prefieres dejarlo listo antes de arrancar, pon `FLOTAPP_ADMIN_CLAVE` en `.env` y entra con `admin` y esa clave. Abre y la documentación de la API en `http://localhost:8000/docs` (botón *Authorize* con el token). Arrancan tres contenedores: `api`, `interfaz` y `recordatorios`. Para usar Gemini, pon tu llave en `.env` y `FLOTAPP_MODO=real`. Para bajar todo: `docker compose down` (agrega `-v` para borrar también los datos).

**Más usuarios:** desde la pestaña *Administración* de la página (solo el dueño) o por consola: `docker compose exec api python -m servicio.usuarios crear maria --rol encargado`. El **encargado** sube y revisa documentos y mantenciones; el **dueño** además aprueba cambios de fecha, envía avisos, crea usuarios y ve el historial.

**En el celular:** abre la página desde el teléfono (misma red) y usa *Agregar a pantalla de inicio*; el botón *Tomar foto* abre la cámara.

**Sin Docker** (dos terminales, entorno activo):

```powershell
$env:FLOTAPP_MODO="simulado"; $env:FLOTAPP_ADMIN_CLAVE="una-clave-larga"; uvicorn servicio.main:app --port 8000
$env:API_URL="http://127.0.0.1:8000"; python interfaz/servidor.py --puerto 8080
python -m servicio.recordatorios            # una vez; con --cada-horas 6 queda corriendo
```

**Línea de comandos** (lee PDF reales, necesita llave): `python src/miniapp.py subir SOAP.pdf` y `python src/miniapp.py resumen`.

### Endpoints

Todo salvo `/salud` y `POST /sesiones` exige `Authorization: Bearer <token>` (401 sin sesión; 403 si el rol no alcanza).

| Método y ruta | Qué hace | Respuestas |
|---|---|---|
| `GET /salud` | Estado y modelo activo (sin sesión) | 200 |
| `POST /sesiones` `{"usuario","clave"}` | Iniciar sesión, devuelve el token | 200 · 401 · 429 tras 5 fallos |
| `GET /configuracion-inicial` · `POST /configuracion-inicial` `{"usuario","clave"}` | Primer uso: ¿falta el dueño? · crearlo y entrar (sin sesión; solo mientras no hay usuarios) | 200 · 201 · **409 ya configurado** · 422 |
| `GET /sesiones/actual` · `DELETE /sesiones/actual` | Quién soy · cerrar sesión | 200 · 204 · 401 |
| `GET /usuarios` · `POST /usuarios` | Listar y crear usuarios (dueño) | 200 · 201 · 403 · 409 · 422 |
| `GET /historial` | Quién cambió qué y cuándo (dueño) | 200 · 403 |
| `POST /documentos` (multipart, campo `archivo`: PDF, JPG o PNG) | Lee el archivo y deja un **borrador** | **202 por revisar** · 200 ya registrado · 413 · 422 · 503 |
| `POST /documentos/lote` (multipart, campo `archivos` repetido, hasta 20) | Subida en masa: lee cada archivo, lo asigna a la patente (o al titular) que trae y deja un borrador por documento; devuelve el resultado de cada archivo y el resumen por vehículo | 200 (los archivos que fallan vienen con su error) · 422 más de 20 o ninguno |
| `GET /borradores` · `GET /borradores/{id}` | Lo leído pendiente de revisar | 200 · 404 |
| `POST /borradores/{id}/confirmar` `{"tipo","patente","vencimiento",...}` | Guarda lo leído con las correcciones | 201 · **409 cambio de fecha pendiente** · 404 · 422 |
| `DELETE /borradores/{id}` | Descarta el borrador | 200 · 404 |
| `GET /resumen` | Todas las patentes, mantenciones, conductores y totales | 200 |
| `GET /documentos/{patente}` | Documentos, estado y mantención de una patente | 200 · 404 · 422 |
| `GET /documentos/{patente}/archivo?tipo=SOAP` | Descarga el PDF o foto original | 200 · 404 |
| `GET /conductores/{id}/archivo` | Descarga la licencia original | 200 · 404 |
| `PUT /vehiculos/{patente}/mantencion` `{"km_actual","ultima_km","cada_km"}` | Registra kilómetros de mantención | 200 · 422 |
| `GET /vehiculos/{patente}/sugerencias` | Fechas según el calendario legal chileno | 200 · 422 |
| `GET /calendario.ics?patente=ABCD12` | Vencimientos futuros para Google/Outlook/teléfono | 200 `text/calendar` |
| `GET /metricas/lectura` | Cuántas lecturas del modelo se corrigieron | 200 |
| `GET /aprobaciones` · `GET /aprobaciones/{id}` | Cambios de fecha en pausa | 200 · 404 |
| `POST /aprobaciones/{id}` `{"aprobar": true}` | Aprobar o rechazar el cambio (dueño) | 200 · 403 · 404 · 422 |
| `GET /recordatorios/pendientes` · `GET /recordatorios/bandeja` | Avisos de hoy · avisos ya enviados a la bandeja | 200 |
| `POST /recordatorios/ejecutar` | Enviar ahora (dueño) | 200 · 403 · 503 si el servidor de correo lo rechaza |
| `POST /consultas` `{"pregunta": "..."}` | Respuesta con fuentes: trámites (corpus) o tu propia flota (`mi_flota.md`, p. ej. "¿qué tengo vencido?") | 200 · 422 · 503 |

Todo error tiene la forma `{"codigo": "...", "mensaje": "..."}` y cada respuesta trae `X-Trace-Id`.

## 5. Cómo comprobar que funciona

```powershell
curl http://localhost:8000/salud
$t = (curl.exe -s -X POST http://localhost:8000/sesiones -H "Content-Type: application/json" -d '{\"usuario\":\"admin\",\"clave\":\"TU_CLAVE\"}' | ConvertFrom-Json).token
curl -X POST http://localhost:8000/documentos -H "Authorization: Bearer $t" -F "archivo=@tests/pdfs_demo/soap_abcd12.pdf"
curl -X POST http://localhost:8000/borradores/ID_DEL_BORRADOR/confirmar -H "Authorization: Bearer $t" -H "Content-Type: application/json" -d '{}'
curl http://localhost:8000/documentos/ABCD12 -H "Authorization: Bearer $t"
```

Esperado: `/salud` → `{"estado":"ok","modelo_activo":"simulado"}`; la subida → 202 con `borrador_id`, patente `ABCD12`, tipo `SOAP`; al confirmar → 201 y el documento aparece en `/documentos/ABCD12`. En la página es lo mismo con clics: subir, revisar, *Confirmar*.

Demostración completa de 7 pasos (levanta sus propios servidores en puertos libres, no toca los tuyos):

```powershell
python ensayo_demo.py
```

## 6. Pruebas

| Comando | Qué comprueba |
|---|---|
| `python -m pytest -q` | Toda la suite: app, RAG, supervisión, API, seguridad, funciones nuevas (borradores, calendario, .ics, recordatorios) y matriz |
| `python registrar_pruebas.py` | 40 casos HTTP (válidos, inválidos, roles y estados) → [docs/registro_pruebas.md](docs/registro_pruebas.md) |
| `python ejecutar_matriz.py` | Matriz de 17 escenarios (válido, inválido, borde), uno o más por requisito → [docs/matriz_pruebas.md](docs/matriz_pruebas.md) |
| `python verificar_riesgos.py` | 14 riesgos con su evidencia ejecutada → [docs/matriz_riesgos.md](docs/matriz_riesgos.md) |
| `python buscar_secretos.py` | Ningún archivo versionado contiene una llave |
| `python verificar_dockerfile.py` | 7 reglas de buenas prácticas en `Dockerfile` (y `interfaz/Dockerfile`) |
| `python verificar_stack.py` | Compose real en puertos 8100/8180: salud, login, datos que sobreviven a un reinicio, recordatorios, sin secretos en la imagen |
| `python probar_en_frio.py` | Clona el último commit y sigue este README con Docker en 5 pasos, sin editar `.env` y creando el dueño en el primer uso (proyecto `flotapp-frio`, puertos 8110/8190; borra todo al terminar) |
| `python medir_guion.py` | El guion de [docs/defensa.md](docs/defensa.md) contra el repositorio: minutos y palabras por bloque, cifras dichas (pruebas, casos, escenarios, riesgos), ids D/LIM/R y los 7 pasos de `ensayo_demo.py` |
| `python -m pytest -q tests/parciales` | Pruebas parciales de la demo (los 7 pasos en memoria), la rúbrica y el medidor del guion |
| `python verificar_gate3.py --con-docker` | Todo lo anterior + puntaje por criterio → [docs/gate3.md](docs/gate3.md) |

`registrar_pruebas.py` y `ejecutar_matriz.py` aceptan `--url http://127.0.0.1:PUERTO` para correr contra un servidor en marcha (así se registró la corrida con Gemini real).

## 7. Decisiones

Resumen; el detalle con alternativas descartadas está en [docs/decisiones.md](docs/decisiones.md).

- **D-01** Gemini lee el PDF; el código calcula estados. **D-02** RAG con citas en vez de ajuste fino.
- **D-03** Modo simulado por omisión; en real sin llave, 503 honesto (no una respuesta falsa).
- **D-04** Un cambio de fecha responde 409 y espera aprobación humana (LangGraph + SQLite).
- **D-05** Errores con formato único, sin eco de la entrada. **D-06** Se valida la patente que devuelve el modelo.
- **D-07** Patentes sin distinguir mayúsculas. **D-08** Filtros de seguridad antes del modelo.
- **D-09** Interfaz con proxy de la biblioteca estándar. **D-10** Imagen `python:3.14-slim`, usuario sin privilegios.
- **D-11** Nada se guarda sin revisar el borrador. **D-12** Recordatorios en un proceso aparte, sin repetir avisos.
- **D-13** Calendario legal como advertencia y exportación `.ics`. **D-14** Originales guardados por huella; fotos JPG/PNG.
- **D-15** Licencias por titular, sin RUT. **D-16** Usuarios con PBKDF2, tokens en memoria y dos roles. **D-17** Solo vencimientos: sin gastos ni documentos que no vencen en el resumen.
- **D-18** El asistente responde sobre tu flota con un fragmento `mi_flota.md` generado al momento.
- **D-19** Subida en masa: el modelo decide a qué vehículo va cada documento, pero cada borrador se sigue confirmando por separado.
- **D-20** Primer uso: sin usuarios, la página crea la cuenta del dueño una sola vez (no hay registro abierto).

## 8. Limitaciones

Detalle y cómo se cerrarían en [docs/limitaciones.md](docs/limitaciones.md); riesgos en [docs/matriz_riesgos.md](docs/matriz_riesgos.md).

- **LIM-01** Precisión de recuperación 0,76, medida sobre preguntas propias. **LIM-02** Una inyección parafraseada no se detecta.
- **LIM-03** Una afirmación falsa sin cifras ni fechas pasa la red de fundamentación. **LIM-04** En modo simulado la recuperación es léxica.
- **LIM-05** La revisión del borrador sirve si la persona mira de verdad. **LIM-06** El corpus no es normativa oficial.
- **LIM-07** Sesiones en memoria y sin HTTPS propio: no exponer a internet sin un proxy con TLS. **LIM-08** Si Gemini cae, las consultas responden 503.
- **LIM-09** Calendario legal solo de vehículos particulares. **LIM-10** Originales sin cifrar en el volumen.
- **LIM-11** Si el proceso de recordatorios se detiene nadie avisa. **LIM-12** La página usa scripts en línea.

Los PDF y fotos se envían a Google Gemini en modo real, y los avisos (patente o titular, tipo y fecha) a tu servidor de correo: no subas documentos que no quieras compartir con esos servicios.

## 9. Estructura

- `servicio/` — API FastAPI: `main.py` (rutas), `logica.py` (casos de uso), `esquemas.py`, `errores.py`, `fallas.py`, `config.py`, `almacen.py` (archivos JSON con cerrojo), `usuarios.py` (login y roles), `auditoria.py` (historial), `recordatorios.py` (avisos, también como proceso), `calendario_legal.py`, `ics.py`.
- `interfaz/` — página web (`index.html`), PWA (`manifest.webmanifest`, `sw.js`, `icono.svg`) y proxy (`servidor.py`) con su `Dockerfile`.
- `src/` — núcleo: `miniapp.py` (lectura de PDF y estados), `servicio_rag.py`, `fundamentacion.py`, `supervision.py`, `prompts.py`, `consumir_gemini.py`.
- `corpus/` — textos que consulta el RAG. `tests/` — pruebas, `datos_demo.json` y PDF de demostración (`tests/pdfs_demo/generar_pdfs.py`).
- `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, `requirements*.txt`, `constraints.txt`.
- Verificadores en la raíz: `casos.py`, `matriz_pruebas.py`, `riesgos.py`, `rubrica_gate3.py` (datos) y `registrar_pruebas.py`, `ejecutar_matriz.py`, `verificar_*.py`, `ensayo_demo.py` (ejecutables).
- `docs/` — ficha, decisiones, limitaciones, matrices, registros, demo, defensa y documentos de Gates anteriores.
- `data/`, `indice/`, `logs/` — se generan al usar la app; no se suben a git.

## 10. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `port is already allocated` al hacer `compose up` | Otro programa usa 8000/8080. Cambia `API_PORT` y `UI_PORT` en `.env`. |
| `/consultas` o `/documentos` responden 503 `modelo_no_disponible` | `FLOTAPP_MODO=real` sin `GEMINI_API_KEY`, o Gemini no responde. Pon la llave en `.env` o usa `simulado`. |
| 409 `requiere_aprobacion` al confirmar un borrador | Trae otra fecha para un documento ya registrado. El dueño aprueba o rechaza con `POST /aprobaciones/{id}` (o en *Por revisar*). |
| No puedo entrar / `sin_usuarios` en el log de la API | Si es la primera vez, la página muestra *Crea la cuenta del dueño*. Si ya existe un dueño y olvidaste la clave, crea otro desde la consola: `docker compose exec api python -m servicio.usuarios crear NOMBRE --rol dueno`. |
| 401 tras reiniciar la API | Las sesiones viven en memoria (LIM-07): vuelve a entrar. |
| 429 `demasiados_intentos` al entrar | 5 claves malas en 5 minutos. Espera 5 minutos. |
| No llegan los correos | Revisa la carpeta de spam, `SMTP_*` y `AVISOS_CORREO_PARA` en `.env` y `docker compose logs recordatorios`. *Enviar ahora* responde 503 `canal_no_disponible` si el servidor rechaza el envío (en Gmail suele ser por usar la clave normal en vez de una contraseña de aplicación). |
| 422 `archivo_invalido` con una foto | Solo PDF, JPG o PNG, y la extensión debe calzar con el contenido. |
| 422 `documento_ilegible` | El modelo no encontró una patente (o titular) válida o un tipo soportado. Revisa que el PDF o la foto sean legibles. |
| La interfaz muestra `api_no_disponible` | La API no está arriba o `API_URL` apunta mal. `docker compose ps` debe mostrar `api` como `healthy`. |
| `ModuleNotFoundError` | Entorno virtual inactivo o faltan dependencias: activa `venv` e instala `requirements-dev.txt`. |
| Errores 429/500 de Gemini | Límite de uso o saturación; la app reintenta 3 veces. Espera unos minutos. |
