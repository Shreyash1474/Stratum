FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && pip check
RUN groupadd -g 10001 stratum && useradd -u 10001 -g stratum -m stratum && mkdir -p /models && chown stratum:stratum /models
COPY --chown=stratum:stratum server.py reranker.py .
USER stratum
CMD ["python","server.py"]
