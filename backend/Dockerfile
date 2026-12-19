FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && pip check
RUN groupadd -g 10001 stratum && useradd -u 10001 -g stratum -m stratum && mkdir -p /data/documents && chown -R stratum:stratum /data
COPY --chown=stratum:stratum . .
USER stratum
EXPOSE 8000
