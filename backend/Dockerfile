FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install indexer and backend dependencies first for better layer caching.
COPY indexer/requirements.txt /app/indexer/requirements.txt
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/indexer/requirements.txt -r /app/backend/requirements.txt

# Copy application code, shared normalization vectors, and metadata-only catalog.
COPY indexer /app/indexer
COPY backend /app/backend
COPY shared /app/shared
COPY data/catalog.json /app/data/catalog.json

RUN mkdir -p /app/data/indexes \
    && sed -i 's/\r$//' /app/backend/entrypoint.sh \
    && chmod +x /app/backend/entrypoint.sh \
    && groupadd --system app \
    && useradd --system --gid app --home /app app \
    && chown -R app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=3).read()"

ENTRYPOINT ["/app/backend/entrypoint.sh"]
