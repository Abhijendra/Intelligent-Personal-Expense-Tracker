FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# SQLite DB and uploads live here; mount a volume to persist them
RUN mkdir -p data/uploads
VOLUME /app/data

EXPOSE 5003

# Bind to 0.0.0.0 so the app is reachable from outside the container
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5003"]
