# Multi-stage Dockerfile for Fallback Assembly
FROM python:3.11-slim as builder

WORKDIR /app

# Install system dependencies needed for native builds & C++ libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Runtime image
FROM python:3.11-slim as runner

WORKDIR /app

# Copy python dependencies from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1

# Copy application source code
COPY app/ ./app/
COPY scripts/ ./scripts/
COPY README.md ./

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
