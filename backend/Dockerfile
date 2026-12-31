FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr ffmpeg libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
RUN useradd -m app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG WITH_AI=true
COPY requirements-ai.txt .
RUN if [ "$WITH_AI" = "true" ]; then pip install --no-cache-dir -r requirements-ai.txt; fi
COPY . .
USER app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
