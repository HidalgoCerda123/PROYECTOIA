# FLOTAPP

Aplicación que avisa cuándo vencen los documentos obligatorios de tus vehículos (Permiso de circulación, Padrón, Revisión técnica y SOAP). Subes cada PDF una vez; **Gemini** lo lee y extrae patente, tipo de documento y fecha de vencimiento; FLOTAPP los guarda y muestra el estado por patente: `VIGENTE`, `POR VENCER` (30 días o menos), `VENCIDO` o `SIN VENCIMIENTO`. Además responde preguntas sobre esos trámites con un servicio RAG que **cita la fuente** (`[soap.md]`), y no cambia una fecha ya registrada sin que una persona lo apruebe.

Se usa de tres formas: una **API HTTP** (FastAPI), una **página web mínima** y la línea de comandos original (`src/miniapp.py`). Todo arranca con `docker compose up`.

Problema, usuarios y criterios de aceptación: [docs/ficha.md](docs/ficha.md). Arquitectura y elección de modelo: [docs/desicion-arquitectura.md](docs/desicion-arquitectura.md).

```
navegador ──> interfaz (proxy, :8080) ──/api/*──> api FastAPI (:8000) ──> miniapp (lectura PDF con Gemini)
                                                        │                 servicio_rag (Chroma + Gemini, citas)
                                                        │                 supervision (LangGraph, pausa humana)
                                                        └── volumen flotapp-datos: flotapp.json + supervision.sqlite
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
| `FLOTAPP_MODO` | `simulado` (sin red: extractor, embeddings y modelo locales) o `real` (Gemini; sin llave responde 503). | `simulado` en Docker; fuera de Docker, `real` si hay llave |
| `API_PORT` / `UI_PORT` | Puertos publicados por compose (cámbialos si 8000/8080 están ocupados). | 8000 / 8080 |
| `FLOTAPP_DATOS` / `FLOTAPP_SUPERVISION` | Dónde se guardan los vehículos y las pausas de aprobación. | `data/flotapp.json`, `data/supervision.sqlite` |

## 4. Cómo arrancar

**Con Docker (recomendado):**

```powershell
docker compose up -d --build --wait
```

Abre la interfaz en `http://localhost:8080` y la documentación de la API en `http://localhost:8000/docs`. Para usar Gemini, pon tu llave en `.env` y `FLOTAPP_MODO=real`. Para bajar todo: `docker compose down` (agrega `-v` para borrar también los datos).

**Sin Docker** (dos terminales, entorno activo):

```powershell
$env:FLOTAPP_MODO="simulado"; uvicorn servicio.main:app --port 8000
$env:API_URL="http://127.0.0.1:8000"; python interfaz/servidor.py --puerto 8080
```

**Línea de comandos** (lee PDF reales, necesita llave): `python src/miniapp.py subir SOAP.pdf` y `python src/miniapp.py resumen`.

### Endpoints

| Método y ruta | Qué hace | Respuestas |
|---|---|---|
| `GET /salud` | Estado y modelo activo | 200 |
| `POST /documentos` (multipart, campo `archivo`) | Lee el PDF y lo registra | 201 nuevo · 200 ya registrado · **409 cambio de fecha pendiente** · 413 · 422 · 503 |
| `GET /documentos/{patente}` | Documentos y estado de una patente | 200 · 404 · 422 |
| `GET /resumen` | Todas las patentes con su estado y totales | 200 |
| `POST /consultas` `{"pregunta": "..."}` | Respuesta RAG con fuentes | 200 · 422 · 503 |
| `GET /aprobaciones/{id}` | Ver un cambio pendiente | 200 · 404 |
| `POST /aprobaciones/{id}` `{"aprobar": true}` | Aprobar o rechazar el cambio | 200 · 404 · 422 |

Todo error tiene la forma `{"codigo": "...", "mensaje": "..."}` y cada respuesta trae `X-Trace-Id`.

## 5. Cómo comprobar que funciona

```powershell
curl http://localhost:8000/salud
curl -X POST http://localhost:8000/documentos -F "archivo=@tests/pdfs_demo/soap_abcd12.pdf"
curl http://localhost:8000/documentos/ABCD12
curl -X POST http://localhost:8000/consultas -H "Content-Type: application/json" -d "{\"pregunta\": \"¿Desde cuándo rige el SOAP anual?\"}"
```

Esperado: `/salud` → `{"estado":"ok","modelo_activo":"simulado"}`; el PDF → 201 con patente `ABCD12`, tipo `SOAP`; la consulta → respuesta con `"fuentes": ["soap.md"]`.

Demostración completa de 7 pasos (levanta sus propios servidores en puertos libres, no toca los tuyos):

```powershell
python ensayo_demo.py
```

## 6. Pruebas

| Comando | Qué comprueba |
|---|---|
| `python -m pytest -q` | Toda la suite: app, RAG, supervisión, API, seguridad y matriz |
| `python registrar_pruebas.py` | 21 casos HTTP (válidos, inválidos, estados) → [docs/registro_pruebas.md](docs/registro_pruebas.md) |
| `python ejecutar_matriz.py` | Matriz de 10 escenarios (válido, inválido, borde) → [docs/matriz_pruebas.md](docs/matriz_pruebas.md) |
| `python verificar_riesgos.py` | 10 riesgos con su evidencia ejecutada → [docs/matriz_riesgos.md](docs/matriz_riesgos.md) |
| `python buscar_secretos.py` | Ningún archivo versionado contiene una llave |
| `python verificar_dockerfile.py` | 7 reglas de buenas prácticas en `Dockerfile` (y `interfaz/Dockerfile`) |
| `python verificar_stack.py` | Compose real en puertos 8100/8180: salud, datos que sobreviven a un reinicio, sin secretos en la imagen |
| `python verificar_gate3.py --con-docker` | Todo lo anterior + puntaje por criterio → [docs/gate3.md](docs/gate3.md) |

`registrar_pruebas.py` y `ejecutar_matriz.py` aceptan `--url http://127.0.0.1:PUERTO` para correr contra un servidor en marcha (así se registró la corrida con Gemini real).

## 7. Decisiones

Resumen; el detalle con alternativas descartadas está en [docs/decisiones.md](docs/decisiones.md).

- **D-01** Gemini lee el PDF; el código calcula estados. **D-02** RAG con citas en vez de ajuste fino.
- **D-03** Modo simulado por omisión; en real sin llave, 503 honesto (no una respuesta falsa).
- **D-04** Un cambio de fecha responde 409 y espera aprobación humana (LangGraph + SQLite).
- **D-05** Errores con formato único, sin eco de la entrada. **D-06** Se valida la patente que devuelve el modelo.
- **D-07** Patentes sin distinguir mayúsculas. **D-08** Filtros de seguridad antes del modelo.
- **D-09** Interfaz mínima con proxy de la biblioteca estándar. **D-10** Imagen `python:3.14-slim`, usuario sin privilegios.

## 8. Limitaciones

Detalle y cómo se cerrarían en [docs/limitaciones.md](docs/limitaciones.md); riesgos en [docs/matriz_riesgos.md](docs/matriz_riesgos.md).

- **LIM-01** Precisión de recuperación 0,76, medida sobre preguntas propias. **LIM-02** Una inyección parafraseada no se detecta.
- **LIM-03** Una afirmación falsa sin cifras ni fechas pasa la red de fundamentación. **LIM-04** En modo simulado la recuperación es léxica.
- **LIM-05** El primer registro de un documento no pide aprobación. **LIM-06** El corpus no es normativa oficial.
- **LIM-07** Un solo usuario, sin login: no exponer a internet. **LIM-08** Si Gemini cae, las consultas responden 503.

Los PDF se envían a Google Gemini en modo real: no subas documentos que no quieras compartir con ese servicio.

## 9. Estructura

- `servicio/` — API FastAPI: `main.py` (rutas), `logica.py` (casos de uso), `esquemas.py`, `errores.py`, `config.py`.
- `interfaz/` — página web (`index.html`) y proxy (`servidor.py`) con su `Dockerfile`.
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
| 409 `requiere_aprobacion` al subir un PDF | Trae otra fecha para un documento ya registrado. Aprueba o rechaza con `POST /aprobaciones/{id}` (o los botones de la página). |
| 422 `documento_ilegible` | El modelo no encontró una patente válida o un tipo soportado. Revisa que el PDF sea legible. |
| La interfaz muestra `api_no_disponible` | La API no está arriba o `API_URL` apunta mal. `docker compose ps` debe mostrar `api` como `healthy`. |
| `ModuleNotFoundError` | Entorno virtual inactivo o faltan dependencias: activa `venv` e instala `requirements-dev.txt`. |
| Errores 429/500 de Gemini | Límite de uso o saturación; la app reintenta 3 veces. Espera unos minutos. |
