FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY pyproject.toml .
COPY app ./app
COPY geofetch ./geofetch
RUN pip install --no-cache-dir --no-deps .
COPY alembic.ini .
COPY alembic ./alembic
COPY tests ./tests
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home app && mkdir -p /var/lib/geoinsight/geofetch && chown -R app:app /var/lib/geoinsight
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
