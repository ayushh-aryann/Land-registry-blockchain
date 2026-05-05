FROM python:3.11-slim

WORKDIR /app

# System deps for Pillow, opencv, torch, web3
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev libgl1 libglib2.0-0 curl docker.io \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/backend/requirements.txt \
    && python -m spacy download en_core_web_sm || true

COPY backend /app/backend

ENV PYTHONPATH=/app
ENV MODEL_DIR=/app/backend/models/saved
EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
