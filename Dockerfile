FROM docker.elastic.co/elasticsearch/elasticsearch:8.17.0 AS elasticsearch
RUN bin/elasticsearch-plugin install --batch analysis-nori

FROM node:20-alpine AS frontend
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
# Refresh the named dependency volume only when its inputs change.
CMD ["sh", "-ec", "if ! sha256sum -c node_modules/.inputs >/dev/null 2>&1; then npm ci; sha256sum package.json package-lock.json > node_modules/.inputs; fi; exec npm run dev"]

FROM python:3.11-slim-bookworm AS python-base
WORKDIR /app
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 1000 appuser

FROM python-base AS backend
COPY apps/backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
USER appuser

FROM python-base AS ml-base
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

FROM ml-base AS reco
COPY apps/reco/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
USER appuser

FROM ml-base AS scripts
COPY scripts/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*
