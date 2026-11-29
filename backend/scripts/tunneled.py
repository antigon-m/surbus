"""Запуск команды с TCP-туннелем до удалённого PostgreSQL.

В некоторых окружениях VPN или HTTP-прокси блокирует прямой TCP до порта
PostgreSQL. Модуль читает ``SURBUS_DATABASE_URL`` (окружение или ``.env``) и,
если хост не локальный, поднимает локальный туннель, а команде передаёт URL,
указывающий на него. Для локальной БД туннель не нужен и команда запускается
как есть.

Примеры::

    python -m scripts.tunneled -- uvicorn app.main:app --reload --port 8000
    python -m scripts.tunneled -- python -m app.cli collect --once

Если прямой доступ перекрывает VPN, укажите физический интерфейс и его адрес::

    python -m scripts.tunneled --bind-device wlan0 --bind-address 10.42.0.190 \
        -- uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence

from sqlalchemy.engine import URL, make_url

from app.core.config import settings
from scripts.pg_tunnel import start_tunnel

_LOCAL_HOSTS = frozenset({"", "localhost", "127.0.0.1", "::1"})


def _command_args(argv: Sequence[str]) -> tuple[argparse.Namespace, list[str]]:
    """Разобрать опции обёртки и отделить запускаемую команду."""

    parser = argparse.ArgumentParser(
        description="Запустить команду с туннелем до PostgreSQL.",
    )
    parser.add_argument(
        "--bind-device",
        help="Интерфейс для обхода VPN (SO_BINDTODEVICE).",
    )
    parser.add_argument(
        "--bind-address",
        help="Исходный адрес физического интерфейса.",
    )
    parser.add_argument(
        "--proxy",
        help="HTTP CONNECT-прокси host:port вместо прямого соединения.",
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="Команда после `--`.",
    )
    args = parser.parse_args(argv)
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    return args, command


def _tunnel_url(url: URL, host: str, port: int) -> str:
    """URL с локальным адресом туннеля и исходными учётными данными."""

    local = url.set(host=host, port=port)
    return local.render_as_string(hide_password=False)


def main(argv: Sequence[str] | None = None) -> int:
    """Поднять туннель (если нужно) и выполнить команду."""

    args, command = _command_args(sys.argv[1:] if argv is None else argv)
    if not command:
        print("Не задана команда. Пример: python -m scripts.tunneled -- uvicorn app.main:app")
        return 2

    url = make_url(settings.DATABASE_URL)
    environment = dict(os.environ)
    server = None

    if url.get_backend_name() == "postgresql" and (url.host or "") not in _LOCAL_HOSTS:
        proxy: tuple[str, int] | None = None
        if args.proxy:
            proxy_host, _, proxy_port = args.proxy.rpartition(":")
            proxy = (proxy_host, int(proxy_port))
        server, address = start_tunnel(
            target_host=url.host or "localhost",
            target_port=url.port or 5432,
            proxy=proxy,
            bind_device=args.bind_device,
            bind_address=args.bind_address,
        )
        environment["SURBUS_DATABASE_URL"] = _tunnel_url(url, address.host, address.port)
        print(
            f"Туннель PostgreSQL: {address.host}:{address.port} -> {url.host}:{url.port or 5432}",
            file=sys.stderr,
        )

    try:
        return subprocess.run(command, env=environment, check=False).returncode
    except KeyboardInterrupt:
        return 130
    finally:
        if server is not None:
            server.close()


if __name__ == "__main__":
    sys.exit(main())
