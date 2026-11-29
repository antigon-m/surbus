"""Локальный TCP-туннель до PostgreSQL через прокси или интерфейс.

Некоторые окружения разработки выпускают наружу только HTTP(S)-трафик через
локальный прокси (например, xray/happ) или заворачивают весь трафик в VPN,
из-за чего прямое TCP-подключение к порту PostgreSQL недоступно. Модуль
поднимает локальный TCP-порт и для каждого входящего соединения открывает
исходящее через HTTP ``CONNECT``-прокси либо напрямую с привязкой к
физическому интерфейсу. Клиенты (psycopg, alembic) подключаются к
``127.0.0.1:<локальный порт>`` как к обычному серверу.

Прямой режим с обходом VPN::

    python -m scripts.pg_tunnel --host 157.228.145.177 --port 5432 \
        --via direct --bind-device wlan0 --bind-address 10.42.0.190 \
        --listen 127.0.0.1:15432

Режим через HTTP-прокси::

    python -m scripts.pg_tunnel --host 157.228.145.177 --port 5432 \
        --via proxy --proxy 127.0.0.1:10809 --listen 127.0.0.1:15432

Модуль также используется программно: :func:`start_tunnel` запускает сервер в
фоновом потоке и возвращает адрес для подключения.
"""

from __future__ import annotations

import argparse
import selectors
import socket
import threading
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TunnelAddress:
    """Адрес локального конца туннеля."""

    host: str
    port: int


def _open_connect_tunnel(
    proxy_host: str,
    proxy_port: int,
    target_host: str,
    target_port: int,
    timeout: float,
) -> socket.socket:
    """Открыть соединение до цели через HTTP ``CONNECT``."""

    sock = socket.create_connection((proxy_host, proxy_port), timeout=timeout)
    request = (
        f"CONNECT {target_host}:{target_port} HTTP/1.1\r\nHost: {target_host}:{target_port}\r\n\r\n"
    )
    sock.sendall(request.encode("ascii"))
    response = b""
    while b"\r\n\r\n" not in response:
        chunk = sock.recv(1024)
        if not chunk:
            raise ConnectionError("Прокси закрыл соединение до ответа на CONNECT")
        response += chunk
        if len(response) > 8192:
            raise ConnectionError("Слишком длинный ответ прокси на CONNECT")
    status_line = response.split(b"\r\n", 1)[0].decode("ascii", "replace")
    if " 200 " not in status_line:
        raise ConnectionError(f"Прокси отклонил CONNECT: {status_line}")
    return sock


def _pump(left: socket.socket, right: socket.socket) -> None:
    """Перекачивать байты между двумя сокетами до закрытия любого из них."""

    selector = selectors.DefaultSelector()
    selector.register(left, selectors.EVENT_READ)
    selector.register(right, selectors.EVENT_READ)
    try:
        while True:
            events = selector.select(timeout=60.0)
            if not events:
                continue
            for key, _mask in events:
                source = key.fileobj
                data = source.recv(65536)  # type: ignore[union-attr]
                if not data:
                    return
                target = right if source is left else left
                target.sendall(data)
    finally:
        selector.close()


def _open_direct_socket(
    target_host: str,
    target_port: int,
    timeout: float,
    bind_device: str | None,
    bind_address: str | None,
) -> socket.socket:
    """Открыть прямое TCP-соединение, при необходимости минуя VPN.

    ``SO_BINDTODEVICE`` вместе с привязкой к адресу физического интерфейса
    заставляет ядро отправить пакеты мимо туннеля по умолчанию.
    """

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    if bind_device:
        sock.setsockopt(socket.SOL_SOCKET, 25, f"{bind_device}\x00".encode("ascii"))
    if bind_address:
        sock.bind((bind_address, 0))
    sock.connect((target_host, target_port))
    return sock


class _TunnelServer:
    """TCP-сервер, пересылающий соединения во внешний туннель."""

    def __init__(
        self,
        *,
        listen_host: str,
        listen_port: int,
        target_host: str,
        target_port: int,
        timeout: float,
        proxy: tuple[str, int] | None = None,
        bind_device: str | None = None,
        bind_address: str | None = None,
    ) -> None:
        self._target = (target_host, target_port)
        self._proxy = proxy
        self._bind_device = bind_device
        self._bind_address = bind_address
        self._timeout = timeout
        self._server = socket.create_server((listen_host, listen_port))
        self._listen = self._server.getsockname()
        self._closed = threading.Event()
        self._thread = threading.Thread(target=self._serve, name="pg-tunnel", daemon=True)

    @property
    def address(self) -> TunnelAddress:
        return TunnelAddress(host=str(self._listen[0]), port=int(self._listen[1]))

    def start(self) -> None:
        self._thread.start()

    def _serve(self) -> None:
        self._server.settimeout(0.5)
        while not self._closed.is_set():
            try:
                client, _ = self._server.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            threading.Thread(
                target=self._handle,
                args=(client,),
                name="pg-tunnel-conn",
                daemon=True,
            ).start()

    def _handle(self, client: socket.socket) -> None:
        upstream: socket.socket | None = None
        try:
            if self._proxy is not None:
                upstream = _open_connect_tunnel(*self._proxy, *self._target, self._timeout)
            else:
                upstream = _open_direct_socket(
                    *self._target,
                    self._timeout,
                    self._bind_device,
                    self._bind_address,
                )
            _pump(client, upstream)
        except OSError:
            pass
        finally:
            for sock in (client, upstream):
                if sock is not None:
                    sock.close()

    def close(self) -> None:
        self._closed.set()
        self._server.close()


def start_tunnel(
    *,
    target_host: str,
    target_port: int = 5432,
    listen_port: int = 0,
    timeout: float = 15.0,
    proxy: tuple[str, int] | None = None,
    bind_device: str | None = None,
    bind_address: str | None = None,
) -> tuple[_TunnelServer, TunnelAddress]:
    """Запустить туннель в фоне и вернуть сервер и локальный адрес.

    :param proxy: адрес HTTP ``CONNECT``-прокси; если не задан, соединение
        открывается напрямую с необязательной привязкой к интерфейсу.
    """

    server = _TunnelServer(
        listen_host="127.0.0.1",
        listen_port=listen_port,
        target_host=target_host,
        target_port=target_port,
        timeout=timeout,
        proxy=proxy,
        bind_device=bind_device,
        bind_address=bind_address,
    )
    server.start()
    return server, server.address


def main() -> None:
    parser = argparse.ArgumentParser(description="TCP-туннель до PostgreSQL.")
    parser.add_argument("--host", required=True, help="Хост PostgreSQL.")
    parser.add_argument("--port", type=int, default=5432, help="Порт PostgreSQL.")
    parser.add_argument("--via", choices=("direct", "proxy"), default="direct", help="Способ.")
    parser.add_argument("--proxy", default="127.0.0.1:10809", help="HTTP-прокси host:port.")
    parser.add_argument("--bind-device", help="Интерфейс для обхода VPN (SO_BINDTODEVICE).")
    parser.add_argument("--bind-address", help="Исходный адрес интерфейса.")
    parser.add_argument("--listen", default="127.0.0.1:15432", help="Локальный адрес host:port.")
    args = parser.parse_args()

    proxy: tuple[str, int] | None = None
    if args.via == "proxy":
        proxy_host, _, proxy_port = args.proxy.rpartition(":")
        proxy = (proxy_host, int(proxy_port))
    listen_host, _, listen_port = args.listen.rpartition(":")
    server = _TunnelServer(
        listen_host=listen_host or "127.0.0.1",
        listen_port=int(listen_port),
        target_host=args.host,
        target_port=args.port,
        timeout=15.0,
        proxy=proxy,
        bind_device=args.bind_device,
        bind_address=args.bind_address,
    )
    print(f"Туннель {server.address.host}:{server.address.port} -> {args.host}:{args.port}")
    server.start()
    try:
        server._thread.join()
    except KeyboardInterrupt:
        server.close()


if __name__ == "__main__":
    main()
