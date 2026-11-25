# syntax=docker/dockerfile:1
FROM python:3.12-slim AS seed
WORKDIR /app
COPY app/bootstrap/download_seed.py ./app/bootstrap/download_seed.py
COPY seed-manifest.json .
ARG DOWNLOAD_SEED=true
ARG SEED_URL=
RUN --mount=type=secret,id=github_token mkdir -p /opt/geoemercency-seed && DOWNLOAD_SEED=$DOWNLOAD_SEED SEED_URL=$SEED_URL python app/bootstrap/download_seed.py

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GEOFETCH_ROOT=/data/geofetch
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY requirements-models.lock .
RUN pip install --no-cache-dir -r requirements-models.lock
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home app && mkdir -p /data/geofetch /var/lib/geoinsight && ln -s /data/geofetch /var/lib/geoinsight/geofetch && chown -R app:app /data /var/lib/geoinsight
COPY --from=seed /opt/geoemercency-seed /opt/geoemercency-seed
ENV ADMIN_BOUNDARIES_PATH=/opt/geoemercency-seed/admin/中国_县.geojson POPULATION_PATH=/opt/geoemercency-seed/population/landscan-mosaic-2025-ambient_China.tif
COPY pyproject.toml .
COPY app ./app
COPY geofetch ./geofetch
RUN pip install --no-cache-dir --no-deps .
COPY alembic.ini .
COPY alembic ./alembic
COPY seed-manifest.json .

USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
