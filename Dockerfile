# ============================================================================
# SZU School of AI x BDSC IEEE Honors Class Affairs & Activity Platform (v12.0.0)
# Stage 1: Frontend Builder (Vue 3 + Vite + ECharts)
# Produces static SPA bundle at /app/frontend/dist
# ============================================================================
FROM node:22-alpine AS frontend-builder

WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then \
        npm ci --no-audit --no-fund; \
    else \
        npm install --no-audit --no-fund; \
    fi

COPY frontend/ ./
RUN npm run build


# ============================================================================
# Stage 2: Python Runtime (FastAPI + Uvicorn + Static SPA + DB Tooling)
# ============================================================================
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_ENV=development \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    TZ=Asia/Shanghai

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir --prefer-binary -r backend/requirements.txt

RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --create-home --shell /usr/sbin/nologin appuser \
    && chown appuser:appgroup /app

COPY --chown=appuser:appgroup backend/ ./backend/
COPY --chown=appuser:appgroup --from=frontend-builder /app/frontend/dist ./frontend/dist
COPY --chown=appuser:appgroup database/ ./database/
COPY --chown=appuser:appgroup scripts/init_database.py ./scripts/init_database.py

USER appuser

EXPOSE 8000

# K8s / Enterprise Readiness Probe: verifies MySQL connectivity, core tables readability, and runtime metrics
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import json, sys, urllib.request; r = urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=4); data = json.loads(r.read().decode('utf-8')); checks = data.get('checks') or {}; ok = r.status == 200 and data.get('status') == 'ready' and checks.get('mysql') == 'ok' and isinstance(checks.get('core_tables'), dict) and isinstance(data.get('db_metrics'), dict); sys.exit(0 if ok else 1)"]

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
