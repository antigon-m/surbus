"""Интерфейс командной строки.

Запустите ``python -m app.cli seed-demo``, чтобы добавить демонстрационные
системные окна и адресные точки. Команда идемпотентна: таблицы заполняются
только когда пусты.
"""

import argparse
import asyncio
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select

from app.db.models.address_point import AddressPoint
from app.db.models.system_window import SystemWindow
from app.db.session import async_session_factory, engine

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


async def _seed_demo_data() -> None:
    async with async_session_factory() as session:
        window_count = int(await session.scalar(select(func.count(SystemWindow.id))) or 0)
        if window_count == 0:
            session.add_all(SystemWindow(**item) for item in DEMO_WINDOWS)

        address_count = int(await session.scalar(select(func.count(AddressPoint.id))) or 0)
        if address_count == 0:
            session.add_all(AddressPoint(**item) for item in DEMO_ADDRESS_POINTS)

        await session.commit()

    await engine.dispose()
    print("Демонстрационные данные добавлены.")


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
    args = parser.parse_args(argv)

    if args.command == "seed-demo":
        asyncio.run(_seed_demo_data())


if __name__ == "__main__":
    main()
