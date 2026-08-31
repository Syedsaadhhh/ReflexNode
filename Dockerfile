# Multi-stage Dockerfile for Reflex Node — Assembly Bay
# Stage 1: Build React TypeScript Frontend
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package.json ./
RUN npm install

COPY frontend/ ./
RUN npm run build

# Stage 2: Python Dependencies Builder
FROM python:3.11-slim AS python-builder
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Stage 3: Runtime Image
FROM python:3.11-slim AS runner
WORKDIR /app

COPY --from=python-builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0

# Copy application source code and reference targets
COPY app/ ./app/
COPY scripts/ ./scripts/
COPY examples/ ./examples/
COPY reflex.yaml ./
COPY README.md ./

# Copy built frontend bundle from Stage 1
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist/

EXPOSE 8080

CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
