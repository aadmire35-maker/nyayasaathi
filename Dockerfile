# Multi-stage single-link Dockerfile for NyayaSaathi on Render
# Builds React + Vite frontend and serves BOTH the SPA and FastAPI API from one HTTPS URL.

FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Minimal runtime libs for Pillow / OpenCV-headless / ONNX Runtime (RapidOCR)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Swap opencv-python -> opencv-python-headless to reduce image size & memory on Render Free tier
COPY backend/requirements.txt ./backend/requirements.txt
RUN sed 's/^opencv-python>=.*/opencv-python-headless>=4.9.0/' ./backend/requirements.txt > /tmp/requirements-docker.txt \
    && pip install --no-cache-dir -r /tmp/requirements-docker.txt \
    && rm -f /tmp/requirements-docker.txt

COPY backend/ ./backend/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Ensure storage directories exist
RUN mkdir -p /app/backend/storage/originals /app/backend/storage/derived

WORKDIR /app/backend
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
