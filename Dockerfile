FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
ENV GEOMIND_STATIC=1 NEXT_PUBLIC_API_URL=/api NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends nginx && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements-core.txt .
RUN pip install --no-cache-dir -r requirements-core.txt
COPY backend/app ./app
COPY --from=ui /ui/out /srv/site
COPY deploy/nginx.conf deploy/start.sh /srv/
RUN mkdir /srv/private_logs && chown www-data /srv/private_logs
ENV PYTHONDONTWRITEBYTECODE=1 PORT=10000
USER www-data
EXPOSE 10000
CMD ["bash","/srv/start.sh"]
