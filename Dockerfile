# Single image serving both the API and the React portal.
#
# One service instead of two: no CORS, no second URL to configure, and half
# the compute cost. The frontend is built here and served by FastAPI as static
# files — see app/main.py.
#
#   docker build -t ticketing .
#
# Local development still uses the separate backend/ and frontend/ Dockerfiles
# via docker-compose, which keep hot reload.

# --- frontend ---------------------------------------------------------------
FROM node:22-alpine AS frontend

WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
# Same origin as the API, so the default relative path is correct and no
# absolute URL needs baking in.
ENV VITE_API_URL=/api/v1
RUN npm run build

# --- backend ----------------------------------------------------------------
FROM python:3.12-slim

ARG CLOUD=aws

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    STATIC_DIR=/app/static

WORKDIR /app

COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip install --no-cache-dir ".[${CLOUD}]"

COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/entrypoint.sh ./entrypoint.sh
COPY --from=frontend /build/dist ./static
RUN chmod +x ./entrypoint.sh

RUN useradd --create-home --uid 10001 appuser && chown -R appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,os,sys; \
sys.exit(0 if urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\",8000)}/health').status==200 else 1)"

# Migrations and first-admin bootstrap run before serving (RULES.md D5).
# Safe on a single instance; concurrent instances would want a separate
# migration job rather than doing this on boot.
CMD ["./entrypoint.sh"]
