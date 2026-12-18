FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/ultralytics

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libsm6 libxext6 libxrender1 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/requirements.txt
COPY stage4_app/backend/requirements.txt /app/stage4_app/backend/requirements.txt
COPY stage4_app/backend/requirements-container.txt /app/requirements-container.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install -r /app/requirements-container.txt

COPY stage4_app/backend /app/stage4_app/backend
COPY examples/evaluation.json /app/examples/evaluation.json
COPY predictive_maintenance/results/baseline_metrics.json /app/predictive_maintenance/results/baseline_metrics.json
COPY stage4_app/sample_data /app/stage4_app/sample_data

RUN useradd --uid 10001 --create-home app \
    && mkdir -p /runtime/uploads /tmp/ultralytics \
    && chown -R app:app /runtime/uploads /tmp/ultralytics
USER 10001:10001

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "/app/stage4_app/backend", "--host", "0.0.0.0", "--port", "8000"]
