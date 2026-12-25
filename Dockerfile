FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Install backend dependencies
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

# Copy backend, idempotent migration script, and dataset (used only if manual seed is run)
COPY backend ./backend
COPY scripts ./scripts
COPY dataset ./dataset

EXPOSE 8000

# Run idempotent schema migrations (never resets DB or duplicates data), then start FastAPI + /mcp
CMD ["sh", "-c", "python scripts/migrate.py && exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]
