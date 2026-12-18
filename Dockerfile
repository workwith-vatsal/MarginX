FROM node:24-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN VITE_HOSTED=true npm run build

FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/alembic.ini .
COPY powerbi/Measures.dax /srv/powerbi/Measures.dax
COPY docs/POWER_BI_GUIDE.md /srv/docs/POWER_BI_GUIDE.md
COPY --from=web /build/dist /srv/frontend/dist
USER 10001:10001
CMD ["python", "-m", "app.start_hosted"]
