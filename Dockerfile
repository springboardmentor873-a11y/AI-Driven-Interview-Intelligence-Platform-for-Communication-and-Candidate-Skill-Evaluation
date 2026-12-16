# Single-container production image: React app served by FastAPI behind gunicorn.
# Works on Render, Railway, Koyeb, Fly.io, Azure App Service and AWS App Runner.
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
COPY frontend/scripts ./scripts
RUN npm ci
COPY frontend .
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 UPLOAD_DIR=/data/uploads
WORKDIR /app
ARG WITH_VISION=false
ARG WHISPER_LOCAL_MODEL=base.en
COPY backend/requirements.txt backend/requirements-vision.txt ./
RUN pip install -r requirements.txt && pip install --no-deps "silero-vad>=5.1" \
 && if [ "$WITH_VISION" = "true" ]; then pip install -r requirements-vision.txt; fi
# Bake the local Whisper model into the image so the first interview does not wait for a download.
# Set --build-arg WHISPER_LOCAL_MODEL= (empty) to skip; the app then downloads on first use or falls back.
ENV HF_HOME=/models WHISPER_LOCAL_MODEL=${WHISPER_LOCAL_MODEL}
RUN mkdir -p /models && if [ -n "$WHISPER_LOCAL_MODEL" ]; then \
    python -c "from faster_whisper import WhisperModel; WhisperModel('${WHISPER_LOCAL_MODEL}', device='cpu', compute_type='int8')" \
    || echo 'Whisper model download failed; the app will fall back to hosted or browser transcripts'; fi
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/alembic.ini backend/gunicorn.conf.py backend/entrypoint.sh ./
COPY --from=web /web/dist ./static
RUN useradd --create-home --uid 10001 app && mkdir -p /data/uploads && chown -R app /data /app /models && chmod +x entrypoint.sh
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/health',timeout=4)"
CMD ["./entrypoint.sh"]
