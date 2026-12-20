FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEMO_MODE=true \
    RESOLVEIQ_DB_PATH=/app/data/resolveiq_data.db

WORKDIR /app

COPY backend/pyproject.toml /app/backend/pyproject.toml
RUN pip install --no-cache-dir \
    fastapi>=0.115.0 \
    httpx>=0.28.0 \
    pydantic>=2.9.0 \
    uvicorn>=0.32.0 \
    pillow>=10.0.0 \
    python-multipart>=0.0.9

COPY backend /app/backend
COPY data /app/data

RUN mkdir -p /app/data /app/backend/private_uploads && \
    adduser --disabled-password --gecos "" appuser && \
    chown -R appuser:appuser /app

USER appuser
WORKDIR /app/backend

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/ready')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
