# Cloud-agnostic image. CLOUD picks which storage SDK is installed, so an
# image built for one cloud never carries the other two.
FROM python:3.12-slim

ARG CLOUD=aws

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependency layer first so app changes don't reinstall the world.
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir ".[${CLOUD}]"

COPY alembic.ini ./
COPY alembic ./alembic

RUN useradd --create-home --uid 10001 appuser && chown -R appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,os,sys; \
sys.exit(0 if urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\",8000)}/health').status==200 else 1)"

# PORT is set by Cloud Run / Container Apps / App Runner.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
