# Imagen de la interfaz web de FLOTAPP. Solo biblioteca estandar de Python: no instala dependencias.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    API_URL=http://api:8000

WORKDIR /app
COPY servidor.py index.html manifest.webmanifest icono.svg sw.js ./

RUN useradd --create-home --uid 10001 app
USER app

EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud', timeout=2)"

CMD ["python", "servidor.py", "--host", "0.0.0.0", "--puerto", "8000"]
