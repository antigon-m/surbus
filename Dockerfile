# syntax=docker/dockerfile:1
#
# Surbus собирается в один образ: статика фронтенда, nginx и FastAPI-приложение
# под управлением supervisord. nginx и uvicorn общаются через unix-сокет,
# локальный TCP внутри контейнера не используется.

# ---------------------------------------------------------------- Фронтенд
FROM node:22-slim AS frontend

WORKDIR /build

# Сначала только манифесты — слой с зависимостями кэшируется отдельно.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# ---------------------------------------------------------------- Runtime
# Дистрибутив зафиксирован намеренно: в bookworm nginx 1.22, где синтаксис
# `listen 443 ssl http2` штатный, а не устаревший (как в trixie с nginx 1.26).
# При переходе на trixie замените директивы на `listen 443 ssl;` + `http2 on;`.
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SURBUS_SITE_ROOT=/srv/static \
    SURBUS_API_SOCKET=/run/surbus/api.sock \
    SURBUS_WORKERS=2

# nginx — обратный прокси и статика, supervisor — менеджер процессов,
# envsubst (gettext-base) — подстановка домена, curl — healthcheck.
RUN apt-get update \
    && apt-get install --no-install-recommends -y \
        nginx \
        openssl \
        supervisor \
        gettext-base \
        curl \
        libpq5 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/app

# Backend ставится из исходников проекта; исходники остаются в /srv/app,
# чтобы uvicorn (`--app-dir .`) и Alembic видели `app/` и `alembic.ini`.
COPY backend/pyproject.toml backend/README.md ./
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic

RUN pip install --upgrade pip \
    && pip install .

# Собранная статика фронтенда.
COPY --from=frontend /build/dist /srv/static

# Конфигурация nginx, supervisord и точка входа.
COPY deploy/nginx/nginx.conf /etc/nginx/nginx.conf
COPY deploy/nginx/templates /etc/nginx/templates
COPY deploy/nginx/snippets /etc/nginx/snippets
COPY deploy/supervisord.conf /etc/supervisor/surbus.conf
COPY deploy/entrypoint.sh /usr/local/bin/surbus-entrypoint

RUN chmod +x /usr/local/bin/surbus-entrypoint \
    && rm -f /etc/nginx/sites-enabled/default \
    && mkdir -p /srv/static /srv/certbot /var/log/nginx /var/cache/nginx/tiles \
    && chown -R www-data:www-data /var/cache/nginx /var/log/nginx

EXPOSE 80 443

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS --unix-socket /run/surbus/api.sock http://localhost/health || exit 1

ENTRYPOINT ["surbus-entrypoint"]
