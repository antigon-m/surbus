"""Интерфейс командной строки.

``python -m app.cli seed-demo`` добавляет демонстрационные системные окна,
адресные точки и пользователя (таблицы заполняются только когда пусты).
``python -m app.cli sync-portal`` загружает реальные данные с транспортного
портала: справочники, маршруты, новости и анимацию движения транспорта.
"""

import argparse
import asyncio
import socket
import time
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlsplit

import httpx
from sqlalchemy import func, select

from app.core.config import PortalSettings, settings
from app.db.models.address_point import AddressPoint
from app.db.models.auth import WebUser
from app.db.models.system_window import SystemWindow
from app.db.session import async_session_factory, engine
from app.services.forecast_sync import sync_forecasts
from app.services.portal import PortalClient, PortalError, describe_error
from app.services.portal_sync import (
    SyncStats,
    sync_animation,
    sync_news,
    sync_regions,
    sync_routes,
    sync_station_routes,
    sync_stations,
    sync_tags,
)
from app.services.schedule_sync import sync_schedules
from app.services.vehicle_collector import VehicleCollector
from app.utils.security import hash_password

DEMO_WINDOWS: tuple[dict[str, Any], ...] = (
    {"name": "Главная", "icon": "home", "url": "/"},
    {"name": "Маршруты", "icon": "route", "url": "/routes"},
    {"name": "Аналитика", "icon": "chart", "url": "/analytics"},
)

DEMO_ADDRESS_POINTS: tuple[dict[str, Any], ...] = (
    {
        "lat": 61.00417,
        "lng": 69.00194,
        "house_number": "1",
        "road": "улица Мира",
        "city": "Ханты-Мансийск",
        "state": "Ханты-Мансийский автономный округ — Югра",
        "region": "Ханты-Мансийский автономный округ — Югра",
        "postcode": "628011",
        "country": "Россия",
    },
    {
        "lat": 61.00250,
        "lng": 69.00450,
        "house_number": "5",
        "road": "улица Чехова",
        "city": "Ханты-Мансийск",
        "state": "Ханты-Мансийский автономный округ — Югра",
        "region": "Ханты-Мансийский автономный округ — Югра",
        "postcode": "628012",
        "country": "Россия",
    },
)


DEMO_USER: dict[str, str] = {
    "login": "demo",
    "password": "demo",
    "description": "Демонстрационный пользователь",
}


async def _seed_demo_data() -> None:
    async with async_session_factory() as session:
        window_count = int(await session.scalar(select(func.count(SystemWindow.id))) or 0)
        if window_count == 0:
            session.add_all(SystemWindow(**item) for item in DEMO_WINDOWS)

        address_count = int(await session.scalar(select(func.count(AddressPoint.id))) or 0)
        if address_count == 0:
            session.add_all(AddressPoint(**item) for item in DEMO_ADDRESS_POINTS)

        user_count = int(await session.scalar(select(func.count(WebUser.id))) or 0)
        if user_count == 0:
            session.add(
                WebUser(
                    login=DEMO_USER["login"],
                    password_hash=hash_password(DEMO_USER["password"]),
                    description=DEMO_USER["description"],
                )
            )

        await session.commit()

    await engine.dispose()
    print("Демонстрационные данные добавлены.")


def _parse_ids(value: str | None) -> list[int] | None:
    """Разобрать строку ``1,2,3`` в список идентификаторов."""

    if not value:
        return None
    return [int(token) for token in value.split(",") if token.strip()]


def _portal_settings(args: argparse.Namespace) -> PortalSettings:
    """Собрать настройки портала с учётом переопределений из CLI."""

    overrides: dict[str, Any] = {}
    for field in ("base_url", "ct", "reg", "token"):
        value = getattr(args, field, None)
        if value is not None:
            overrides["t" if field == "token" else field] = value
    return settings.PORTAL.model_copy(update=overrides)


async def _sync_portal(args: argparse.Namespace) -> None:
    portal = _portal_settings(args)

    route_ids = _parse_ids(args.rids)
    stats = SyncStats()

    async with (
        PortalClient(
            url=portal.base_url,
            token=portal.t,
            ct=portal.ct,
            reg=portal.reg,
            timeout_s=portal.timeout_s,
            connect_timeout_s=portal.connect_timeout_s,
        ) as client,
        async_session_factory() as session,
    ):
        if args.what in ("reference", "all"):
            stats.regions = await sync_regions(session, client)
            stats.stations = await sync_stations(session, client)
            if args.tag_entity_type:
                stats.tags = await sync_tags(session, client, args.tag_entity_type)

            routes = await sync_routes(session, client, route_ids=route_ids)
            stats.routes = routes.routes
            stats.subroutes = routes.subroutes
            stats.route_points = routes.route_points
            stats.route_stations = routes.route_stations

            if not args.skip_station_routes:
                links = await sync_station_routes(
                    session,
                    client,
                    limit=args.station_limit,
                )
                stats.station_routes = links.station_routes

        if args.what in ("news", "all"):
            stats.news = await sync_news(session, client)

        if args.what in ("animation", "all"):
            animation = await sync_animation(
                session,
                client,
                route_ids=route_ids,
                batch_size=args.batch_size or portal.animation_batch,
                prune=not args.no_prune,
            )
            stats.animations = animation.animations
            stats.animations_removed = animation.animations_removed

        if args.what in ("schedules", "all"):
            schedules = await sync_schedules(session, client, limit=args.schedule_limit)
            stats.schedules = schedules.routes
            stats.schedule_points = schedules.points

        if args.what in ("forecasts", "all"):
            forecasts = await sync_forecasts(
                session,
                client,
                limit=args.forecast_limit,
                concurrency=args.forecast_concurrency,
                vehicles=not args.no_vehicle_forecasts,
            )
            stats.forecast_stations = forecasts.stations
            stats.forecasts = forecasts.forecasts
            stats.vehicle_forecasts = forecasts.vehicle_forecasts
            stats.forecast_failures = forecasts.failed

    await engine.dispose()

    print("Синхронизация с порталом завершена.")
    for line in stats.lines():
        print(f"  {line}")


async def _collect(args: argparse.Namespace) -> None:
    """Собрать GPS-наблюдения транспорта: один такт или цикл."""

    collector_settings = settings.COLLECTOR.model_copy(
        update={
            "interval_s": args.interval or settings.COLLECTOR.interval_s,
            "store_history": not args.no_history,
        }
    )
    collector = VehicleCollector(_portal_settings(args), collector_settings)

    if args.once:
        stats = await collector.poll_once()
        await engine.dispose()
        if stats is None:
            raise RuntimeError("Не удалось выполнить сбор GPS")
        print("Сбор GPS завершён.")
        for line in stats.lines():
            print(f"  {line}")
        return

    print(
        f"Сбор GPS запущен: интервал {collector_settings.interval_s:g} с, "
        f"история {'включена' if collector_settings.store_history else 'выключена'}. "
        "Остановка — Ctrl+C."
    )
    try:
        await collector.run()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await engine.dispose()
    print("Сбор GPS остановлен.")


async def _check_portal(args: argparse.Namespace) -> bool:
    """Проверить доступность портала: DNS-разрешение и одна читающая команда.

    Проба отвечает на вопрос «видит ли этот хост портал»: если команда
    ``getRegions.php`` проходит, то сеть в порядке и сбой в другом месте.
    """

    portal = _portal_settings(args)
    parts = urlsplit(portal.base_url)
    host = parts.hostname or ""
    port = parts.port or (443 if parts.scheme == "https" else 80)

    print(f"Проверка портала: {portal.base_url}")
    print(f"  контроллер ct={portal.ct}, регион reg={portal.reg}")

    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        print(f"  DNS: ошибка — {describe_error(exc)}")
        return False
    addresses = sorted({str(info[4][0]) for info in infos})
    print(f"  DNS: {host} → {', '.join(addresses)}")

    started = time.monotonic()
    try:
        async with PortalClient(
            url=portal.base_url,
            token=portal.t,
            ct=portal.ct,
            reg=portal.reg,
            timeout_s=portal.timeout_s,
            connect_timeout_s=portal.connect_timeout_s,
        ) as client:
            payload = await client.call("getRegions.php")
    except (PortalError, httpx.HTTPError) as exc:
        elapsed = time.monotonic() - started
        print(f"  HTTP: ошибка за {elapsed:.2f} с — {describe_error(exc)}")
        return False

    elapsed = time.monotonic() - started
    count = len(payload) if isinstance(payload, list) else 0
    print(f"  HTTP: ok за {elapsed:.2f} с, регионов получено: {count}")
    return True


def main(argv: Sequence[str] | None = None) -> None:
    """Точка входа консольного скрипта ``surbus``."""

    parser = argparse.ArgumentParser(
        prog="surbus",
        description="Утилиты сервиса Surbus.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser(
        "seed-demo",
        help="Заполнить пустые таблицы демонстрационными данными.",
    )

    sync = subparsers.add_parser(
        "sync-portal",
        help="Загрузить данные с транспортного портала в локальную БД.",
    )
    sync.add_argument(
        "--what",
        choices=("all", "reference", "news", "animation", "schedules", "forecasts"),
        default="all",
        help="Что синхронизировать (по умолчанию всё).",
    )
    sync.add_argument("--base-url", help="URL apiRequest.php портала.")
    sync.add_argument("--ct", type=int, help="Номер контроллера портала.")
    sync.add_argument("--reg", type=int, help="Идентификатор региона.")
    sync.add_argument("--token", help="Токен портала (по умолчанию публичный).")
    sync.add_argument(
        "--tag-entity-type",
        type=int,
        action="append",
        help="Тип сущности для getTags.php (можно указать несколько раз).",
    )
    sync.add_argument(
        "--rids",
        help="Идентификаторы маршрутов через запятую (для маршрутов и анимации).",
    )
    sync.add_argument(
        "--batch-size",
        type=int,
        help="Сколько маршрутов передавать за один запрос анимации.",
    )
    sync.add_argument(
        "--skip-station-routes",
        action="store_true",
        help="Не запрашивать связи остановка→маршрут (экономит запросы).",
    )
    sync.add_argument(
        "--station-limit",
        type=int,
        help="Ограничить число остановок для связей (для отладки).",
    )
    sync.add_argument(
        "--no-prune",
        action="store_true",
        help="Не удалять из БД транспорт, отсутствующий в выдаче портала.",
    )
    sync.add_argument(
        "--schedule-limit",
        type=int,
        help="Ограничить число маршрутов при импорте расписаний (для отладки).",
    )
    sync.add_argument(
        "--forecast-limit",
        type=int,
        help="Ограничить число остановок при импорте прогнозов (для отладки).",
    )
    sync.add_argument(
        "--forecast-concurrency",
        type=int,
        default=8,
        help="Сколько запросов прогнозов выполнять параллельно (по умолчанию 8).",
    )
    sync.add_argument(
        "--no-vehicle-forecasts",
        action="store_true",
        help="Не запрашивать прогнозы по отдельным транспортным средствам.",
    )

    collect = subparsers.add_parser(
        "collect",
        help="Собирать GPS-наблюдения транспорта с портала.",
    )
    collect.add_argument(
        "--once",
        action="store_true",
        help="Выполнить один такт сбора и завершиться.",
    )
    collect.add_argument(
        "--interval",
        type=float,
        help="Пауза между опросами, секунды (по умолчанию из настроек).",
    )
    collect.add_argument(
        "--no-history",
        action="store_true",
        help="Обновлять только текущее состояние, не сохранять историю GPS.",
    )
    collect.add_argument("--base-url", help="URL apiRequest.php портала.")
    collect.add_argument("--ct", type=int, help="Номер контроллера портала.")
    collect.add_argument("--reg", type=int, help="Идентификатор региона.")
    collect.add_argument("--token", help="Токен портала (по умолчанию публичный).")

    check = subparsers.add_parser(
        "check-portal",
        help="Проверить доступность транспортного портала с этого хоста.",
    )
    check.add_argument("--base-url", help="URL apiRequest.php портала.")
    check.add_argument("--ct", type=int, help="Номер контроллера портала.")
    check.add_argument("--reg", type=int, help="Идентификатор региона.")
    check.add_argument("--token", help="Токен портала (по умолчанию публичный).")
    args = parser.parse_args(argv)

    if args.command == "seed-demo":
        asyncio.run(_seed_demo_data())
    elif args.command == "sync-portal":
        try:
            asyncio.run(_sync_portal(args))
        except (PortalError, httpx.HTTPError) as exc:
            parser.exit(status=2, message=f"Ошибка синхронизации: {describe_error(exc)}\n")
    elif args.command == "collect":
        try:
            asyncio.run(_collect(args))
        except (PortalError, httpx.HTTPError) as exc:
            parser.exit(status=2, message=f"Ошибка сбора GPS: {describe_error(exc)}\n")
    elif args.command == "check-portal":
        ok = asyncio.run(_check_portal(args))
        parser.exit(status=0 if ok else 2)


if __name__ == "__main__":
    main()
