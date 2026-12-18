# Imagen de la API de FLOTAPP. Sin secretos: GEMINI_API_KEY se entrega al arrancar (compose / docker run -e).
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLOTAPP_DATOS=/app/data/flotapp.json \
    FLOTAPP_SUPERVISION=/app/data/supervision.sqlite

WORKDIR /app

# 1) dependencias primero: un cambio de codigo no reinstala todo
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt

# 2) despues el codigo y el corpus
COPY src/ src/
COPY servicio/ servicio/
COPY corpus/ corpus/

# 3) usuario sin privilegios, dueno solo de las carpetas que escribe
RUN useradd --create-home --uid 10001 app \
    && mkdir -p data indice logs \
    && chown -R app:app data indice logs
USER app

EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud', timeout=2)"

CMD ["uvicorn", "servicio.main:app", "--host", "0.0.0.0", "--port", "8000"]
