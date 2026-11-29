#!/bin/sh
# Точка входа контейнера: конфигурация nginx, миграции, запуск процессов.
set -eu

DOMAIN="${SURBUS_DOMAIN:-surbus.space}"

# Каталог сертификата в /etc/letsencrypt/live часто не совпадает с apex-доменом:
# certbot называет его по первому -d (например, www.surbus.space).
CERT_NAME="${SURBUS_CERT_NAME:-$DOMAIN}"
CERT="/etc/letsencrypt/live/${CERT_NAME}/fullchain.pem"
CERT_KEY="/etc/letsencrypt/live/${CERT_NAME}/privkey.pem"

# Автоподбор: переменная не задана, каталога apex нет, но есть www-вариант.
if [ ! -f "$CERT" ] && [ -z "${SURBUS_CERT_NAME:-}" ] \
   && [ -f "/etc/letsencrypt/live/www.${DOMAIN}/fullchain.pem" ]; then
    CERT_NAME="www.${DOMAIN}"
    CERT="/etc/letsencrypt/live/${CERT_NAME}/fullchain.pem"
    CERT_KEY="/etc/letsencrypt/live/${CERT_NAME}/privkey.pem"
fi

mkdir -p /run/surbus /var/log/nginx /var/cache/nginx/tiles /srv/certbot
chown -R www-data:www-data /run/surbus /var/cache/nginx /var/log/nginx

# Убираем сокет от предыдущего запуска: иначе bind завершится EADDRINUSE.
rm -f /run/surbus/api.sock

# Рендерим конфигурацию серверов, подставляя домен и имя каталога сертификата.
# Остальные переменные nginx ($uri, $host, ...) envsubst не трогает.
render() {
    SURBUS_DOMAIN="$DOMAIN" SURBUS_CERT_NAME="$CERT_NAME" \
        envsubst '${SURBUS_DOMAIN} ${SURBUS_CERT_NAME}' < "$1" > /etc/nginx/conf.d/default.conf
}

if [ -f "$CERT" ] && [ -f "$CERT_KEY" ]; then
    echo "[entrypoint] Сертификат: ${CERT}"
    render /etc/nginx/templates/https.conf.template
elif [ "${SURBUS_ALLOW_HTTP_ONLY:-0}" = "1" ]; then
    echo "[entrypoint] Сертификат $CERT не найден — режим HTTP-only (bootstrap)." >&2
    render /etc/nginx/templates/http-only.conf.template
else
    echo "[entrypoint] Сертификат не найден: ${CERT} / ${CERT_KEY}" >&2
    echo "[entrypoint] Домен ${DOMAIN}, каталог сертификата задаётся SURBUS_CERT_NAME." >&2
    echo "[entrypoint] Примонтируйте /etc/letsencrypt или задайте SURBUS_ALLOW_HTTP_ONLY=1 для первичного выпуска сертификата." >&2
    exit 1
fi

# Конфиг проверяется до миграций: иначе при ошибке nginx контейнер уходит в
# цикл перезапусков и каждый раз заново прогоняет Alembic.
echo "[entrypoint] Проверяю конфигурацию nginx…"
nginx -t

if [ "${SURBUS_RUN_MIGRATIONS:-1}" = "1" ]; then
    echo "[entrypoint] Применяю миграции Alembic…"
    alembic -c /srv/app/alembic.ini upgrade head
fi

echo "[entrypoint] Запускаю nginx и API…"
exec supervisord -c /etc/supervisor/surbus.conf
