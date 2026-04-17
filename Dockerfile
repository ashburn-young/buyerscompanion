FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install dependencies first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY api.py auth.py config.py ingestion.py orchestrator.py comms.py storage.py ./
COPY function_app.py host.json data.xlsx ./
COPY analysis/ analysis/

# Copy pre-built static frontend (build with: cd web && npx next build)
COPY static/ static/

# Create directories for runtime data and a non-root user
RUN mkdir -p /app/output /app/uploads && \
    groupadd --system --gid 1001 app && \
    useradd --system --uid 1001 --gid app --home /app --shell /usr/sbin/nologin app && \
    chown -R app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3).status == 200 else 1)"

CMD ["gunicorn", "api:app", "--bind", "0.0.0.0:8000", "--timeout", "600", "--workers", "2", "--worker-class", "uvicorn.workers.UvicornWorker"]
