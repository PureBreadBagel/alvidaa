# External Launcher (no-root) container image for alvidaa.
# Keeps server/keys/ out of the image (bind-mounted at runtime via compose.yaml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ALVIDAA_PORT=8765

WORKDIR /app

COPY server/requirements.txt /app/server/requirements.txt
RUN pip install --no-cache-dir -r /app/server/requirements.txt

COPY server/vidaa_server.py server/pair.py server/setup.py server/weather.py server/config.json /app/server/
COPY launcher /app/launcher
COPY tools/homebrew/catalog.json /app/tools/homebrew/catalog.json

RUN mkdir -p /app/server/keys /app/server/iconcache \
    && chmod 700 /app/server/keys

EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import os, urllib.request; port = os.environ.get('ALVIDAA_PORT', '8765'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/status', timeout=3)"

CMD ["python3", "server/vidaa_server.py"]
