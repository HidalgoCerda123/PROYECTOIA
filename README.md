# FLOTAPP

Mini aplicación de línea de comandos que alerta sobre documentos obligatorios de vehículos próximos a vencer (Permiso de circulación, Padrón, Revisión técnica y SOAP).

Subes los documentos una sola vez como PDF. La aplicación usa el modelo **Gemini** de Google para leer cada PDF, extrae la patente, el tipo de documento y la fecha de vencimiento, los guarda localmente y te muestra un resumen de vencimientos por patente.

## Requisitos previos

- **Python 3.10 o superior** (desarrollado con Python 3.14). Verifica con `python --version`.
- **Git**.
- **Una llave de API de Gemini** (gratuita). Se obtiene en [Google AI Studio](https://aistudio.google.com/apikey) iniciando sesión con una cuenta de Google y pulsando "Create API key".
- Uno o más documentos de vehículo **en formato PDF**.

## Instalación

Los comandos están escritos para **Windows (PowerShell)**; abajo se indica la diferencia en macOS/Linux.

### 1. Descargar el repositorio

```powershell
git clone https://github.com/HidalgoCerda123/PROYECTOIA.git
cd PROYECTOIA
```

### 2. Crear y activar el entorno virtual

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

Si PowerShell rechaza el script de activación con un error de "ejecución de scripts deshabilitada", ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentarlo.

En macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

Sabrás que quedó activo porque el prompt empieza con `(venv)`.

### 3. Instalar las dependencias

```powershell
pip install -r requirements.txt
```

### 4. Configurar la llave de API

Copia la plantilla de variables de entorno:

```powershell
copy .env.example .env
```

(en macOS/Linux: `cp .env.example .env`)

Abre el archivo `.env` y reemplaza `tu_llave_aqui` por tu llave real:

```
GEMINI_API_KEY=AIza...tu_llave_real
```

El archivo `.env` nunca se sube a GitHub (está en `.gitignore`).

## Uso

Todos los comandos se ejecutan **con el entorno virtual activado** y desde la raíz del proyecto.

### Registrar documentos

```powershell
python src/miniapp.py subir ruta\al\documento.pdf
```

Puedes pasar varios PDF a la vez:

```powershell
python src/miniapp.py subir SOAP.pdf PADRON.pdf PERMISO_CIRCULACION.pdf REVISION_TECNICA.pdf
```

Por cada archivo verás una línea como:

```
OK SOAP.pdf: TRGJ62 - SOAP - vence 2027-03-31
```

Si subes otro documento del mismo tipo y patente, reemplaza al anterior (si la fecha es distinta, antes te pide aprobar el cambio).

### Ver el resumen de vencimientos

```powershell
python src/miniapp.py resumen
```

Ejemplo de salida:

```
Patente TRGJ62
  SOAP                     2027-03-31   VIGENTE (156 dias)
  Permiso de circulacion   2027-03-31   VIGENTE (156 dias)
  Revision tecnica         2027-05-31   VIGENTE (217 dias)
  Padron                   -            SIN VENCIMIENTO
```

Estados posibles:

| Estado | Significado |
|---|---|
| `VIGENTE` | Vence en más de 30 días |
| `POR VENCER` | Vence dentro de los próximos 30 días |
| `VENCIDO` | La fecha de vencimiento ya pasó |
| `SIN VENCIMIENTO` | El documento no vence (por ejemplo, el Padrón) |

Los datos registrados se guardan en `data/flotapp.json` (se crea automáticamente la primera vez que subes un documento).

## Servicio de consultas con RAG (Gate 2)

Además de leer PDF, FLOTAPP incluye un servicio que responde preguntas sobre los documentos de un vehículo y sobre cómo los trata la app. Busca en los textos de `corpus/`, y cada respuesta cita el archivo que la respalda (por ejemplo `[soap.md]`).

Con el entorno activo, desde la raíz del proyecto:

```powershell
python src/servicio_rag.py indexar                      # crea o actualiza el índice (solo reprocesa lo que cambió)
python src/servicio_rag.py preguntar "¿Desde cuándo rige el SOAP anual?"
python src/servicio_rag.py preguntar                    # pregunta de ejemplo
python src/servicio_rag.py prompts                      # historial de versiones del prompt
```

Ejemplo de salida:

```
Respuesta:
Los seguros anuales rigen desde el 1 de abril hasta el 31 de marzo del año siguiente [soap.md].
Fuentes: ['soap.md']
trace_id=... | recuperacion 1173 ms | generacion 1168 ms | total 2343 ms | costo US$ 0.000238
```

- **Agregar documentos:** copia archivos `.md` o `.txt` a `corpus/` y ejecuta `indexar`. El índice (carpeta `indice/`, no se sube a git) se crea la primera vez y después se reutiliza.
- **Modo sin red:** `FLOTAPP_MODO=simulado` usa embeddings locales y un modelo simulado (sirve para probar sin llave; los costos que muestra son estimados). Sin definirlo, usa el modo real si hay `GEMINI_API_KEY`.
- **Si no hay información suficiente** en el corpus, responde "No tengo información suficiente y verificada..." y no inventa fuentes.
- **Logs:** una línea JSON por evento, con `trace_id`, en `logs/flotapp.jsonl`; el consumo por consulta queda en `logs/consumo.jsonl`. Nunca se registra la pregunta ni el texto de los documentos, solo largos y huellas.

### Cambiar una fecha registrada (con aprobación humana)

```powershell
python src/supervision.py TRGJ62 SOAP 2027-03-31
```

Muestra la fecha actual y la nueva, y pide `¿Aprobar? [s/N]`. Solo si respondes `s` se escribe en `data/flotapp.json`.

La pausa se guarda en disco (`data/supervision.sqlite`), así que puedes dejarla pendiente y decidir después, incluso tras cerrar el programa:

```powershell
python src/supervision.py TRGJ62 SOAP 2027-03-31 --diferir     # imprime un THREAD_ID; no se modifica nada
python src/supervision.py reanudar THREAD_ID aprobar           # o: rechazar
```

El comando `subir` también pasa por esta aprobación: si el PDF trae una fecha distinta de la ya registrada para esa patente y tipo, te muestra el cambio y lo aplica solo si respondes `s`. El primer registro de un documento no pide aprobación.

### Verificar el entorno y correr las pruebas

```powershell
python verificar_entorno.py          # versiones, llave definida (sin mostrarla) e índice con datos
python -m pytest tests -v            # incluye tests/test_gate2.py (los 4 criterios no compensables)
python src/evaluar_recuperacion.py real   # precisión y exhaustividad sobre el corpus
```

La documentación del Gate 2 está en `docs/`: `gate2-evaluacion.md` (calidad, costo y latencia), `gate2-personalizacion.md` (RAG vs fine-tuning vs PEFT), `gate2-riesgos-gobernanza.md` (matriz de riesgos, prompts y supervisión) y `gate2-autoevaluacion.md`.

## Scripts adicionales

- **Probar la conexión con Gemini** (útil para verificar que la llave funciona):

  ```powershell
  python src/consumir_gemini.py
  ```

  Si todo está bien, imprime una respuesta corta del modelo.

- **Comparar modelos** (`src/comparar_modelos.py`): script usado para decidir qué modelo emplear. Requiere PDF de prueba en `~/Documents/DOCS_CAMIONETAS` con nombres específicos, por lo que **no es necesario para usar la aplicación**. Sus resultados ya están en `docs/resultados_comparacion.json`.

## Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `Falta GEMINI_API_KEY en el archivo .env` | No creaste el `.env` o no está en la raíz del proyecto. Repite el paso 4. |
| `ModuleNotFoundError` | El entorno virtual no está activo o faltó instalar dependencias. Activa `venv` y ejecuta `pip install -r requirements.txt`. |
| `No se encontro el archivo` / `El archivo no es un PDF` | Revisa la ruta; solo se aceptan archivos `.pdf`. Si la ruta tiene espacios, enciérrala entre comillas. |
| Errores 429, 500 o 503 | La API de Gemini está saturada o llegaste a su límite de uso. La aplicación reintenta 3 veces sola; si persiste, espera unos minutos. |
| La patente o fecha salen incorrectas | Verifica que el PDF sea legible y corresponda a uno de los cuatro tipos de documento soportados. |

## Estructura del proyecto

- `src/miniapp.py` : aplicación principal (comandos `subir` y `resumen`).
- `src/consumir_gemini.py` : cliente de la API de Gemini (peticiones, reintentos, manejo de errores).
- `src/comparar_modelos.py` : script de comparación de modelos de IA.
- `src/servicio_rag.py` : servicio RAG (indexación incremental, recuperación, filtro de inyección, generación con cita, logs y consumo).
- `src/prompts.py` : registro versionado de prompts.
- `src/supervision.py` : grafo LangGraph con pausa humana (`interrupt()`) para cambiar fechas registradas.
- `src/evaluar_recuperacion.py` : mide precisión y exhaustividad de la recuperación.
- `corpus/` : textos que consulta el servicio RAG.
- `indice/`, `logs/` : índice persistido y logs; se generan al usar el servicio y no se suben a git.
- `verificar_entorno.py` : comprueba dependencias, llave e índice.
- `data/` : documentos registrados (`flotapp.json`); se genera al usar la app y no se sube al repositorio.
- `docs/` : decisión de arquitectura (`desicion-arquitectura.md`), diagramas y resultados de la comparación de modelos.
- `tests/` : pruebas (`test_miniapp.py`, `test_rag.py` y `test_gate2.py`).
- `requirements.txt` : dependencias de Python con versiones fijas.
- `.env.example` : plantilla de variables de entorno, sin valores reales.

## Notas de seguridad

- Ningún secreto va escrito en el código ni en archivos versionados; la llave de API vive solo en tu `.env`.
- Los PDF se envían a la API de Google Gemini para ser leídos. No subas documentos que no quieras compartir con ese servicio.
