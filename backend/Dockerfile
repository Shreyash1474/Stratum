FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng poppler-utils && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && pip check
RUN groupadd -g 10001 stratum && useradd -u 10001 -g stratum -m stratum && mkdir -p /data/documents && chown -R stratum:stratum /data
COPY --chown=stratum:stratum . .
RUN python -m app.classifier_train --output /app/ml_artifacts && python -m app.anomaly_train --output /app/ml_artifacts/anomaly && chmod -R a-w /app/ml_artifacts
USER stratum
EXPOSE 8000
