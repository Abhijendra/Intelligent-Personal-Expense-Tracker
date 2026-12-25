# Stage 1: build the React frontend
FROM node:22-slim AS frontend

WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ .
RUN npm run build

# Stage 2: the Python app, which also serves the built frontend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend /frontend/dist frontend/dist

# Uploaded statements live here; mount a volume to persist them.
# The database is external: pass DATABASE_URL when running the container.
RUN mkdir -p data/uploads
VOLUME /app/data

EXPOSE 5003

# Bind to 0.0.0.0 so the app is reachable from outside the container
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5003"]
