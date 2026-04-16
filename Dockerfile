FROM python:3.13-slim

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

# Create directories for runtime data
RUN mkdir -p /app/output /app/uploads

EXPOSE 8000

CMD ["gunicorn", "api:app", "--bind", "0.0.0.0:8000", "--timeout", "600", "--workers", "2", "--worker-class", "uvicorn.workers.UvicornWorker"]
