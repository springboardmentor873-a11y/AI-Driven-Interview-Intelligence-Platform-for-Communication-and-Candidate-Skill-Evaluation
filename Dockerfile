# SmartHire AI — Production Dockerfile
# Serves the FastAPI backend and Stitch UI templates in a single hardened container.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

# System libraries for psycopg2 / healthcheck curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root runtime user
RUN groupadd -r smarthire && useradd -r -g smarthire -m smarthire

WORKDIR /app

# Install Python dependencies first for better Docker layer caching
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/backend/requirements.txt

# Copy backend code and Stitch HTML frontend templates
COPY backend /app/backend
COPY stitch_smarthire_ai_design_system /app/stitch_smarthire_ai_design_system

# Prepare writable upload directories and entrypoint permissions
RUN mkdir -p /app/backend/uploads/resumes /app/backend/uploads/audio \
    && chmod +x /app/backend/entrypoint.sh \
    && chown -R smarthire:smarthire /app

WORKDIR /app/backend
USER smarthire

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT}/health || exit 1

ENTRYPOINT ["/app/backend/entrypoint.sh"]
