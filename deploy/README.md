# Surbus · развёртывание

Каталог содержит всё, что нужно контейнеру приложения: конфигурацию nginx,
supervisord и точку входа.

```text
deploy/
├── entrypoint.sh              # домен → nginx-конфиг, миграции, nginx -t, supervisord
├── supervisord.conf           # процессы api (uvicorn, unix-сокет) и nginx
└── nginx/
    ├── nginx.conf             # http-контекст: gzip, log_format, кэш тайлов
    ├── snippets/
    │   ├── proxy-params.conf      # заголовки и таймауты для proxy_pass
    │   ├── security-headers.conf  # HSTS и базовые security-заголовки
    │   └── ssl-params.conf        # TLS 1.2/1.3, шифры, кэш сессий
    └── templates/
        ├── https.conf.template    # боевой режим: 444, HTTP→www, apex→www, www
        └── http-only.conf.template# bootstrap без сертификата
```

## Требования

Docker Engine 24+ и Docker Compose 2.24+ (используется `env_file.required`).

## Как собирается образ

`Dockerfile` в корне — многостадийный:

1. `node:22-slim` собирает фронтенд (`npm ci && npm run build`) в `/build/dist`.
2. `python:3.12-slim-bookworm` ставит backend (`pip install .`), nginx, supervisor и
   копирует статику в `/srv/static`. Дистрибутив зафиксирован намеренно:
   в bookworm nginx 1.22, где `listen 443 ssl http2` — штатный синтаксис, а не
   устаревший (в trixie с nginx 1.26+ nginx пишет warning).

nginx и uvicorn общаются через unix-сокет `/run/surbus/api.sock`
(`--uds` у uvicorn + `proxy_pass http://unix:…`). Локальный TCP внутри
контейнера не используется.

## Сертификаты

Контейнер монтирует `/etc/letsencrypt` с хоста. Достаточно только файлов
самого сертификата — `options-ssl-nginx.conf` и `ssl-dhparams.pem` не нужны:
TLS-параметры берутся из `snippets/ssl-params.conf` внутри образа.

```text
/etc/letsencrypt/live/www.surbus.space/fullchain.pem
/etc/letsencrypt/live/www.surbus.space/privkey.pem
```

Каталог `live/…` certbot называет по первому `-d`, поэтому он может быть
`www.surbus.space` или `surbus.space`. Значение задаётся переменной
`SURBUS_CERT_NAME` (по умолчанию `www.<домен>`); если переменная пуста, точка
входа сама проверяет оба варианта.

Выпуск до первого запуска (порт 80 должен быть свободен):

```bash
sudo certbot certonly --standalone -d surbus.space -d www.surbus.space
```

Убедитесь, что сертификат покрывает и apex — иначе браузер не дойдёт до
редиректа `https://surbus.space → https://www.surbus.space`:

```bash
sudo openssl x509 -in /etc/letsencrypt/live/www.surbus.space/cert.pem -noout -text \
  | grep -A1 'Subject Alternative Name'
```

Продление и перезагрузка nginx:

```bash
sudo certbot renew --quiet
docker compose exec app nginx -s reload
```

Если сертификата ещё нет, можно поднять контейнер в режиме bootstrap
(`SURBUS_ALLOW_HTTP_ONLY=1`) — nginx будет отдавать сайт по HTTP без
редиректов, чтобы пройти ACME-проверку.

## Кэш тайлов

Скачанные тайлы (`cd frontend && npm run tiles:download`) лежат в
`frontend/public/map-tiles` и монтируются в `/srv/static/map-tiles:ro`.
Отсутствующие тайлы nginx проксирует на OpenStreetMap и кэширует в томе
`nginx_cache`.
